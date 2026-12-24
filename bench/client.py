"""Streaming chat client: the single measurement instrument for every backend.

All backends (llama-server, Ollama, vLLM, SGLang, hosted APIs) are driven through the same
OpenAI-compatible ``/chat/completions`` streaming call, so timings are comparable.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Literal

import httpx

from bench.config import BackendConfig

REQUEST_TIMEOUT_S = 600.0
ERROR_BODY_CHARS = 300


@dataclass
class RequestRecord:
    request_uid: str
    item_id: str
    phase: Literal["quality", "perf"]
    concurrency: int
    repetition: int
    index: int
    warmup: bool
    t_send: float = 0.0  # time.perf_counter() just before the request is sent
    chunk_times: list[float] = field(default_factory=list)  # seconds after t_send, content chunks only
    content: str = ""
    reasoning_chars: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    usage_missing: bool = True  # True until a usage object arrives
    finish_reason: str | None = None
    status: int | None = None
    error: str | None = None
    t_end: float = 0.0  # time.perf_counter() when the stream ended (or failed)

    def to_json(self) -> dict:
        return asdict(self)


def has_reasoning_leak(r: RequestRecord) -> bool:
    """True when the model emitted reasoning although thinking was supposed to be off."""
    # "</think>" alone covers templates that put the opening tag in the generation prompt.
    return r.reasoning_chars > 0 or "<think>" in r.content or "</think>" in r.content


def _apply_event(event: dict, record: RequestRecord) -> None:
    """Fold one parsed SSE event into the record."""
    if event.get("error"):
        record.error = f"stream error: {json.dumps(event['error'])[:ERROR_BODY_CHARS]}"
        return
    usage = event.get("usage")
    if isinstance(usage, dict):
        record.prompt_tokens = usage.get("prompt_tokens", record.prompt_tokens)
        record.completion_tokens = usage.get("completion_tokens", record.completion_tokens)
        record.usage_missing = False
    for choice in event.get("choices") or []:
        delta = choice.get("delta") or {}
        reasoning = delta.get("reasoning_content") or delta.get("reasoning")
        if reasoning:
            record.reasoning_chars += len(reasoning)
        content = delta.get("content")
        if content:
            record.chunk_times.append(time.perf_counter() - record.t_send)
            record.content += content
        if choice.get("finish_reason"):
            record.finish_reason = choice["finish_reason"]


async def stream_chat(
    client: httpx.AsyncClient,
    cfg: BackendConfig,
    messages: list[dict],
    max_tokens: int,
    extra: dict,
    record: RequestRecord,
) -> RequestRecord:
    """Stream one chat completion into ``record``. Never raises: failures land in status/error.

    ``t_send`` is taken just before the request goes to the HTTP client, so TTFT/E2E include any
    connection-pool wait and connection setup (TCP/TLS) on a cold connection. The stream is always read
    to its end (even after ``[DONE]`` or an error) so the connection is returned to the pool for reuse.
    """
    body = {
        "model": cfg.model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "temperature": 0,
        "max_tokens": max_tokens,
        **cfg.extra_body,
        **extra,
    }
    headers = {}
    if cfg.api_key_env:
        key = os.environ.get(cfg.api_key_env)
        if not key:
            record.error = f"environment variable {cfg.api_key_env} is not set"
            record.t_send = record.t_end = time.perf_counter()
            return record
        headers["Authorization"] = f"Bearer {key}"

    record.usage_missing = True
    record.t_send = time.perf_counter()
    try:
        async with client.stream(
            "POST",
            f"{cfg.base_url.rstrip('/')}/chat/completions",
            json=body,
            headers=headers,
            timeout=REQUEST_TIMEOUT_S,
        ) as response:
            record.status = response.status_code
            if response.status_code >= 400:
                text = (await response.aread()).decode("utf-8", errors="replace")
                record.error = f"HTTP {response.status_code}: {text[:ERROR_BODY_CHARS]}"
            else:
                finished = False  # after [DONE] or an error: keep draining, ignore the rest
                async for line in response.aiter_lines():
                    if finished or not line.startswith("data:"):
                        continue  # blank separators, ': keep-alive' comments, other SSE fields
                    payload = line[len("data:"):].strip()
                    if payload == "[DONE]":
                        finished = True
                        continue
                    if not payload:
                        continue
                    try:
                        event = json.loads(payload)
                    except json.JSONDecodeError:
                        record.error = f"malformed SSE payload: {payload[:ERROR_BODY_CHARS]}"
                        finished = True
                        continue
                    if isinstance(event, dict):
                        _apply_event(event, record)
                        finished = record.error is not None
    except Exception as exc:  # noqa: BLE001 - a benchmark request must never raise
        record.error = f"{type(exc).__name__}: {exc}"[:ERROR_BODY_CHARS]
    record.t_end = time.perf_counter()
    return record

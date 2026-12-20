"""Streaming client for the OpenAI-compatible chat completions API.

llama.cpp (``llama-server``), Ollama, vLLM, SGLang and most hosted APIs all speak this
API, so one client measures every setup the same way.
"""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from llmbench.config import Target
from llmbench.metrics import RequestResult


def _delta_text(chunk: dict[str, Any]) -> str:
    choices = chunk.get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    # Reasoning models stream their thinking separately; it is still generated output.
    return (delta.get("content") or "") + (delta.get("reasoning_content") or "")


async def stream_chat(
    client: httpx.AsyncClient,
    target: Target,
    prompt_id: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float = 0.0,
    seed: int | None = 0,
    clock=time.perf_counter,
) -> RequestResult:
    """Send one streaming request and time every content chunk."""
    body: dict[str, Any] = {
        "model": target.model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if seed is not None:
        body["seed"] = seed
    body.update(target.extra_body)

    res = RequestResult(prompt_id=prompt_id, t_start=clock())
    chunks = 0
    try:
        async with client.stream(
            "POST",
            f"{target.base_url.rstrip('/')}/chat/completions",
            json=body,
            headers=target.headers(),
        ) as resp:
            if resp.status_code != 200:
                text = (await resp.aread()).decode(errors="replace")[:300]
                res.error = f"HTTP {resp.status_code}: {text}"
                res.t_end = clock()
                return res
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if "error" in chunk:
                    res.error = f"stream error: {json.dumps(chunk['error'])[:300]}"
                    break
                if _delta_text(chunk):
                    now = clock()
                    if res.t_first is None:
                        res.t_first = now
                    res.chunk_times.append(now)
                    res.t_end = now
                    chunks += 1
                usage = chunk.get("usage")
                if usage and usage.get("completion_tokens") is not None:
                    res.output_tokens = int(usage["completion_tokens"])
                    res.prompt_tokens = usage.get("prompt_tokens")
                    res.tokens_from_usage = True
    except httpx.HTTPError as exc:
        res.error = f"{type(exc).__name__}: {exc}"[:300]

    if not res.tokens_from_usage:
        # No usage block: one content chunk is counted as one token.
        res.output_tokens = chunks
    if res.t_end is None:
        res.t_end = clock()
    if res.error is None and res.t_first is None:
        res.error = "no content received"
    return res

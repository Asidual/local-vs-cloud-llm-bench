import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from bench.client import RequestRecord, has_reasoning_leak, stream_chat
from bench.config import BackendConfig


def make_cfg(**kw) -> BackendConfig:
    base = dict(id="t", placement="local", engine="llamacpp", base_url="http://x/v1", model="m")
    base.update(kw)
    return BackendConfig(**base)


def make_record() -> RequestRecord:
    return RequestRecord(
        request_uid="u1", item_id="i1", phase="quality", concurrency=1, repetition=0, index=0, warmup=False
    )


def sse(*events) -> bytes:
    out = []
    for e in events:
        out.append(e if isinstance(e, str) else "data: " + json.dumps(e))
        out.append("")
    return ("\n".join(out) + "\n").encode()


def delta(content=None, **extra):
    d = {k: v for k, v in dict(content=content, **extra).items() if v is not None}
    return {"choices": [{"delta": d, "finish_reason": None}]}


async def run(handler, cfg=None, extra=None, record=None):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        return await stream_chat(
            client,
            cfg or make_cfg(),
            [{"role": "user", "content": "hi"}],
            16,
            extra or {},
            record or make_record(),
        )


def ok(body: bytes):
    return lambda request: httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})


async def test_stream_chat_parses_chunks_and_usage():
    body = sse(
        delta("a"),
        delta("b"),
        {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}},
        "data: [DONE]",
    )
    r = await run(ok(body))
    assert r.content == "ab"
    assert r.completion_tokens == 2
    assert r.prompt_tokens == 7
    assert len(r.chunk_times) == 2
    assert r.chunk_times == sorted(r.chunk_times)
    assert r.usage_missing is False
    assert r.finish_reason == "stop"
    assert r.status == 200
    assert r.error is None
    assert r.t_end >= r.t_send + r.chunk_times[-1]


async def test_stream_chat_flags_missing_usage():
    r = await run(ok(sse(delta("a"), "data: [DONE]")))
    assert r.content == "a"
    assert r.usage_missing is True
    assert r.completion_tokens is None
    assert r.prompt_tokens is None


async def test_stream_chat_counts_reasoning():
    r = await run(ok(sse(delta(reasoning_content="hmm"), delta("ok"), "data: [DONE]")))
    assert r.reasoning_chars == 3
    assert r.content == "ok"
    assert len(r.chunk_times) == 1  # reasoning deltas are not content chunks
    assert has_reasoning_leak(r) is True

    r2 = await run(ok(sse(delta(reasoning="abcd"), "data: [DONE]")))
    assert r2.reasoning_chars == 4

    r3 = await run(ok(sse(delta("<think>x</think>y"), "data: [DONE]")))
    assert r3.reasoning_chars == 0
    assert has_reasoning_leak(r3) is True

    r5 = await run(ok(sse(delta("steps...</think>answer"), "data: [DONE]")))
    assert has_reasoning_leak(r5) is True  # opening tag was in the generation prompt

    r4 = await run(ok(sse(delta("clean"), "data: [DONE]")))
    assert has_reasoning_leak(r4) is False


async def test_stream_chat_ignores_comments_and_blank_events():
    body = (b": keep-alive\n\n" + sse(delta("a"), "data: [DONE]"))
    r = await run(ok(body))
    assert r.content == "a"
    assert r.error is None


async def test_stream_chat_http_error_recorded():
    def handler(request):
        return httpx.Response(429, text="rate limited " + "x" * 1000)

    r = await run(handler)
    assert r.status == 429
    assert r.error is not None and "429" in r.error and "rate limited" in r.error
    assert len(r.error) < 400
    assert r.content == ""
    assert r.t_end >= r.t_send


async def test_stream_chat_network_error_recorded():
    def handler(request):
        raise httpx.ConnectError("boom")

    r = await run(handler)
    assert r.status is None
    assert r.error is not None and "ConnectError" in r.error


async def test_stream_chat_request_shape_and_merge_order():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=sse("data: [DONE]"))

    cfg = make_cfg(api_key_env="BENCH_TEST_KEY", extra_body={"top_k": 5, "chat_template_kwargs": {"a": 1}})
    import os

    os.environ["BENCH_TEST_KEY"] = "sekret"
    try:
        await run(handler, cfg=cfg, extra={"top_k": 9, "chat_template_kwargs": {"b": 2}})
    finally:
        del os.environ["BENCH_TEST_KEY"]
    assert seen["url"] == "http://x/v1/chat/completions"
    assert seen["auth"] == "Bearer sekret"
    b = seen["body"]
    assert b["model"] == "m" and b["stream"] is True and b["temperature"] == 0 and b["max_tokens"] == 16
    assert b["stream_options"] == {"include_usage": True}
    assert b["top_k"] == 9  # extra overrides cfg.extra_body
    assert b["chat_template_kwargs"] == {"b": 2}  # replaced, not deep-merged


async def test_stream_chat_no_auth_header_without_key_env():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, content=sse("data: [DONE]"))

    await run(handler)
    assert seen["auth"] is None


async def test_stream_chat_missing_key_env_is_recorded_not_raised(monkeypatch):
    monkeypatch.delenv("BENCH_NOPE", raising=False)
    r = await run(ok(sse("data: [DONE]")), cfg=make_cfg(api_key_env="BENCH_NOPE"))
    assert r.error is not None and "BENCH_NOPE" in r.error


async def test_record_to_json_is_serializable():
    r = await run(ok(sse(delta("a"), "data: [DONE]")))
    d = r.to_json()
    assert json.loads(json.dumps(d)) == d
    assert d["content"] == "a" and d["request_uid"] == "u1" and d["phase"] == "quality"


async def test_stream_chat_reuses_one_connection_across_requests():
    """Reading the stream to its end lets the pool keep the connection: no TCP connect inside TTFT."""
    accepted = []
    payload = sse(delta("a"), delta("b"), "data: [DONE]")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            accepted.append(1)
            super().setup()

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for part in (payload[:20], payload[20:]):
                self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        cfg = make_cfg(base_url=f"http://127.0.0.1:{server.server_port}/v1")
        async with httpx.AsyncClient() as client:
            for _ in range(3):
                r = await stream_chat(client, cfg, [{"role": "user", "content": "hi"}], 8, {}, make_record())
                assert r.error is None and r.content == "ab"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert len(accepted) == 1

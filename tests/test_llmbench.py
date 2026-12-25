import asyncio
import json
from pathlib import Path

import httpx
import pytest

from llmbench.client import stream_chat
from llmbench.config import Target, load_targets
from llmbench.metrics import RequestResult, percentile, summarize
from llmbench.prompts import default_prompts, prompt_set_sha256
from llmbench.report import render
from llmbench.runner import BenchParams, build_run_file, now_utc, run_level, run_target

TARGET = Target(name="fake", base_url="http://fake/v1", model="m")


def sse(chunks: list[dict], done: bool = True) -> bytes:
    lines = [f"data: {json.dumps(c)}\n\n" for c in chunks]
    if done:
        lines.append("data: [DONE]\n\n")
    return "".join(lines).encode()


def token(text: str) -> dict:
    return {"choices": [{"delta": {"content": text}}]}


USAGE = {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 3}}


def transport_for(body: bytes, status: int = 200, seen: list | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(json.loads(request.content))
        return httpx.Response(status, content=body, headers={"content-type": "text/event-stream"})

    return httpx.MockTransport(handler)


def fake_clock(step: float = 0.1):
    t = [0.0]

    def clock() -> float:
        t[0] += step
        return t[0]

    return clock


def run_stream(transport, **kw):
    async def go():
        async with httpx.AsyncClient(transport=transport) as c:
            return await stream_chat(c, TARGET, "p1", [{"role": "user", "content": "hi"}],
                                     max_tokens=8, **kw)

    return asyncio.run(go())


# --- metrics ---------------------------------------------------------------------------

def test_percentile_matches_linear_interpolation():
    xs = [1.0, 2.0, 3.0, 4.0]
    assert percentile(xs, 0) == 1.0
    assert percentile(xs, 100) == 4.0
    assert percentile(xs, 50) == pytest.approx(2.5)
    assert percentile(xs, 95) == pytest.approx(3.85)
    assert percentile([], 50) is None
    assert percentile([7.0], 95) == 7.0


def test_request_metrics_and_summary():
    r = RequestResult("p", t_start=0.0, t_first=0.5, t_end=1.5,
                      chunk_times=[0.5, 1.0, 1.5], output_tokens=3, tokens_from_usage=True)
    assert r.ttft == 0.5
    assert r.tpot == pytest.approx(0.5)
    assert r.inter_chunk_gaps() == pytest.approx([0.5, 0.5])
    failed = RequestResult("q", t_start=0.0, t_end=0.1, error="HTTP 500: boom")
    s = summarize([r, failed], concurrency=2, wall_s=2.0)
    assert s["requests"] == 2 and s["errors"] == 1
    assert s["ttft_ms"]["p50"] == 500.0
    assert s["tpot_ms"]["p50"] == 500.0
    assert s["output_tok_per_s"] == 1.5
    assert s["per_user_tok_per_s_p50"] == 2.0
    assert s["error_samples"] == ["HTTP 500: boom"]


def test_to_dict_stores_relative_times():
    r = RequestResult("p", t_start=100.0, t_first=100.25, t_end=101.0,
                      chunk_times=[100.25, 101.0], output_tokens=2)
    d = r.to_dict()
    assert d["t_start"] == 0.0 and d["t_first"] == 0.25 and d["chunk_times"] == [0.25, 1.0]


# --- client ----------------------------------------------------------------------------

def test_stream_uses_usage_block_and_times_chunks():
    seen: list = []
    body = sse([{"choices": [{"delta": {"role": "assistant"}}]}, token("Hel"), token("lo"),
                token("!"), USAGE])
    r = run_stream(transport_for(body, seen=seen), clock=fake_clock())
    assert r.ok and r.error is None
    assert r.output_tokens == 3 and r.prompt_tokens == 12 and r.tokens_from_usage
    assert len(r.chunk_times) == 3
    assert r.ttft == pytest.approx(0.1)  # start at 0.1, first content chunk at 0.2
    req = seen[0]
    assert req["stream"] is True and req["stream_options"] == {"include_usage": True}
    assert req["model"] == "m" and req["max_tokens"] == 8 and req["temperature"] == 0.0


def test_stream_without_usage_counts_chunks():
    r = run_stream(transport_for(sse([token("a"), token("b")])), clock=fake_clock())
    assert r.output_tokens == 2 and not r.tokens_from_usage and r.ok


def test_stream_reports_http_error():
    r = run_stream(transport_for(b'{"error":"model not found"}', status=404))
    assert not r.ok and r.error.startswith("HTTP 404") and "model not found" in r.error


def test_stream_reports_error_event_and_empty_stream():
    r = run_stream(transport_for(sse([{"error": {"message": "context too long"}}])))
    assert not r.ok and "context too long" in r.error
    r = run_stream(transport_for(sse([])))
    assert not r.ok and r.error == "no content received"


def test_stream_reports_connection_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    r = run_stream(httpx.MockTransport(handler))
    assert not r.ok and "ConnectError" in r.error


def test_api_key_is_sent_from_env_and_never_stored(monkeypatch):
    monkeypatch.setenv("FAKE_KEY", "sk-test-123")
    t = Target(name="x", base_url="http://fake/v1", model="m", api_key_env="FAKE_KEY")
    assert t.headers() == {"Authorization": "Bearer sk-test-123"}
    assert "sk-test-123" not in json.dumps(t.describe())
    monkeypatch.delenv("FAKE_KEY")
    with pytest.raises(RuntimeError, match="FAKE_KEY"):
        t.headers()


# --- config ----------------------------------------------------------------------------

def test_load_targets(tmp_path: Path):
    p = tmp_path / "t.toml"
    p.write_text('[[target]]\nname = "a"\nbase_url = "http://x/v1"\nmodel = "m"\nquant = "Q4_K_M"\n',
                 encoding="utf-8")
    [t] = load_targets(p)
    assert t.name == "a" and t.quant == "Q4_K_M"


@pytest.mark.parametrize("body,msg", [
    ("", "no \\[\\[target\\]\\]"),
    ('[[target]]\nname = "a"\nbase_url = "u"\n', "missing 'model'"),
    ('[[target]]\nname = "a"\nbase_url = "u"\nmodel = "m"\nport = 1\n', "unknown keys"),
    ('[[target]]\nname = "a"\nbase_url = "u"\nmodel = "m"\n'
     '[[target]]\nname = "a"\nbase_url = "u"\nmodel = "m"\n', "duplicate"),
])
def test_load_targets_rejects_bad_files(tmp_path: Path, body: str, msg: str):
    p = tmp_path / "t.toml"
    p.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match=msg):
        load_targets(p)


def test_example_targets_file_loads():
    example = Path(__file__).resolve().parents[1] / "targets.example.toml"
    assert len(load_targets(example)) >= 2


# --- prompts ---------------------------------------------------------------------------

def test_prompt_set_is_stable_and_mixed():
    a, b = default_prompts(), default_prompts()
    assert prompt_set_sha256(a) == prompt_set_sha256(b)
    assert len({p["id"] for p in a}) == len(a) == 16
    assert [p["size"] for p in a[:3]] == ["short", "medium", "long"]
    longest = max(len(p["messages"][1]["content"]) for p in a)
    assert longest > 4000  # the long prompts carry all passages


# --- runner ----------------------------------------------------------------------------

class NoGpu:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def result(self):
        return {"gpu_mem_baseline_mib": None, "gpu_mem_peak_mib": None}


def counting_transport():
    state = {"in_flight": 0, "max_in_flight": 0, "calls": 0}

    async def handler(request):
        state["calls"] += 1
        state["in_flight"] += 1
        state["max_in_flight"] = max(state["max_in_flight"], state["in_flight"])
        await asyncio.sleep(0.01)
        state["in_flight"] -= 1
        return httpx.Response(200, content=sse([token("a"), token("b"), USAGE]))

    return httpx.MockTransport(handler), state


def test_run_level_respects_concurrency():
    transport, state = counting_transport()
    params = BenchParams(concurrency=[4])
    prompts = default_prompts()

    async def go():
        async with httpx.AsyncClient(transport=transport) as c:
            return await run_level(c, TARGET, prompts, 4, 10, params)

    results, wall = asyncio.run(go())
    assert len(results) == 10 and all(r.ok for r in results)
    assert state["calls"] == 10 and state["max_in_flight"] == 4
    assert [r.prompt_id for r in results[:2]] == [prompts[0]["id"], prompts[1]["id"]]
    assert wall > 0


def test_run_target_and_report(tmp_path: Path):
    transport, state = counting_transport()
    params = BenchParams(concurrency=[1, 2], requests_min=3, requests_per_slot=1, warmup=1)
    prompts = default_prompts()
    body = asyncio.run(run_target(TARGET, prompts, params, transport=transport,
                                  sampler_factory=NoGpu, log=lambda s: None))
    assert state["calls"] == 1 + 3 + 3
    run = build_run_file(TARGET, prompts, params, body, now_utc(), tmp_path)
    assert run["params"]["requests_per_level"] == {"1": 3, "2": 3}
    assert run["params"]["prompt_set_sha256"] == prompt_set_sha256(prompts)
    assert [lv["summary"]["concurrency"] for lv in run["levels"]] == [1, 2]
    json.dumps(run)  # serialisable
    text = render([run])
    assert text.count("\n| fake (burst) |") == 2  # library default: all users start at once


def test_run_target_fails_fast_when_warmup_fails():
    transport = transport_for(b"nope", status=503)
    params = BenchParams(concurrency=[1], warmup=1)
    with pytest.raises(RuntimeError, match="warm-up request failed: HTTP 503"):
        asyncio.run(run_target(TARGET, default_prompts(), params, transport=transport,
                               sampler_factory=NoGpu, log=lambda s: None))

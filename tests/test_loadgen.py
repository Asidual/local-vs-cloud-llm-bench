import asyncio

import pytest

from bench.client import RequestRecord
from bench.loadgen import run_level, warmup_and_window
from bench.metrics import aggregate_reps, summarize_level


def make_record(index=0, warmup=False, *, t_send=0.0, ttft=0.5, n_chunks=4, e2e=1.0, error=None,
                completion_tokens=None, reasoning_chars=0, usage_missing=False, content="abcd") -> RequestRecord:
    chunk_times = [ttft + 0.1 * i for i in range(n_chunks)]
    return RequestRecord(
        request_uid=f"u{index}", item_id="i", phase="perf", concurrency=1, repetition=0, index=index,
        warmup=warmup, t_send=t_send, chunk_times=chunk_times, content=content,
        reasoning_chars=reasoning_chars,
        completion_tokens=n_chunks if completion_tokens is None else completion_tokens,
        usage_missing=usage_missing, error=error, t_end=t_send + e2e,
    )


def test_warmup_and_window():
    assert warmup_and_window(1) == (4, 50)
    assert warmup_and_window(8) == (8, 50)
    assert warmup_and_window(16) == (16, 64)


async def test_run_level_counts_and_warmup_flags():
    async def send(index: int, warmup: bool) -> RequestRecord:
        await asyncio.sleep(0.001)
        return make_record(index, warmup)

    n_warmup, n_measured = warmup_and_window(8)
    records = await run_level(send, 8, n_warmup, n_measured)
    assert len(records) == 8 + 50
    assert sorted(r.index for r in records) == list(range(58))
    assert {r.index for r in records if r.warmup} == set(range(8))
    assert sum(not r.warmup for r in records) == 50


async def test_run_level_never_exceeds_concurrency():
    in_flight = 0
    max_in_flight = 0

    async def send(index: int, warmup: bool) -> RequestRecord:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.002)
        in_flight -= 1
        return make_record(index, warmup)

    await run_level(send, 4, 4, 50)
    assert max_in_flight == 4


async def test_run_level_fewer_requests_than_workers():
    async def send(index: int, warmup: bool) -> RequestRecord:
        return make_record(index, warmup)

    records = await run_level(send, 8, 1, 2)
    assert len(records) == 3


async def test_run_level_propagates_send_exception_and_cancels_others():
    cancelled = 0

    async def send(index: int, warmup: bool) -> RequestRecord:
        nonlocal cancelled
        if index == 2:
            raise RuntimeError("boom")
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled += 1
            raise
        return make_record(index, warmup)

    with pytest.raises(RuntimeError, match="boom"):
        await run_level(send, 3, 0, 10)
    assert cancelled == 2


async def test_run_level_propagates_cancellation():
    async def send(index: int, warmup: bool) -> RequestRecord:
        await asyncio.sleep(10)
        return make_record(index, warmup)

    task = asyncio.create_task(run_level(send, 2, 0, 10))
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


def test_summarize_flags_errors_over_one_percent():
    records = [make_record(i, t_send=float(i), ttft=0.5, e2e=1.0) for i in range(98)]
    records += [make_record(98 + i, t_send=98.0 + i, ttft=50.0, e2e=99.0, error="HTTP 500") for i in range(2)]
    # warm-up records are ignored entirely
    records.append(make_record(200, warmup=True, error="HTTP 500"))
    s = summarize_level(records)
    assert s["n"] == 100
    assert s["errors"] == 2
    assert s["error_rate"] == pytest.approx(0.02)
    assert s["error_flag"] is True
    assert s["ttft_p95"] == pytest.approx(0.5)  # error records excluded from latency percentiles
    assert s["e2e_p95"] == pytest.approx(1.0)


def test_summarize_one_error_in_hundred_is_not_flagged():
    records = [make_record(i) for i in range(99)] + [make_record(99, error="x")]
    s = summarize_level(records)
    assert s["error_rate"] == pytest.approx(0.01)
    assert s["error_flag"] is False


def test_summarize_percentiles_and_token_stats():
    records = [make_record(i, ttft=0.1 * (i + 1), n_chunks=4, completion_tokens=10 + i) for i in range(5)]
    s = summarize_level(records)
    assert s["ttft_p50"] == pytest.approx(0.3)
    assert s["output_tokens_mean"] == pytest.approx(12.0)
    assert s["output_tokens_min"] == 10
    assert s["itl_p50"] == pytest.approx(0.1)
    assert s["tpot_p50"] is not None
    assert s["usage_missing_count"] == 0


def test_summarize_throughput_window():
    # two requests: [10, 12] and [11, 14] -> window 4 s; 30 + 50 completion tokens -> 20 tok/s
    records = [
        make_record(0, t_send=10.0, e2e=2.0, completion_tokens=30),
        make_record(1, t_send=11.0, e2e=3.0, completion_tokens=50),
    ]
    s = summarize_level(records)
    assert s["window_s"] == pytest.approx(4.0)
    assert s["output_tok_per_s"] == pytest.approx(20.0)
    assert s["req_per_s"] == pytest.approx(0.5)


def test_summarize_window_includes_errored_times_but_tokens_do_not():
    records = [
        make_record(0, t_send=0.0, e2e=1.0, completion_tokens=10),
        make_record(1, t_send=1.0, e2e=4.0, error="timeout", completion_tokens=999),
    ]
    s = summarize_level(records)
    assert s["window_s"] == pytest.approx(5.0)
    assert s["output_tok_per_s"] == pytest.approx(2.0)


def test_summarize_reasoning_leak_counted_and_excluded_from_latency():
    records = [make_record(i, ttft=0.5) for i in range(3)]
    records.append(make_record(3, ttft=30.0, reasoning_chars=5))
    records.append(make_record(4, ttft=30.0, content="<think>x</think>y"))
    s = summarize_level(records)
    assert s["n"] == 5
    assert s["reasoning_leak_count"] == 2
    assert s["ttft_p95"] == pytest.approx(0.5)


def test_summarize_counts_usage_missing_and_handles_missing_metrics():
    # single-chunk responses have no TPOT and no ITL: those stats are None, not an exception
    records = [make_record(i, n_chunks=1, usage_missing=True, completion_tokens=None) for i in range(3)]
    s = summarize_level(records)
    assert s["usage_missing_count"] == 3
    assert s["tpot_p50"] is None and s["tpot_p95"] is None
    assert s["itl_p50"] is None and s["itl_p95"] is None
    assert s["ttft_p50"] is not None


def test_summarize_all_errors_and_empty():
    s = summarize_level([make_record(i, error="x") for i in range(3)])
    assert s["error_rate"] == 1.0
    assert s["ttft_p50"] is None
    assert s["output_tokens_mean"] is None and s["output_tokens_min"] is None
    assert s["output_tok_per_s"] == 0.0
    empty = summarize_level([make_record(0, warmup=True)])
    assert empty["n"] == 0
    assert empty["error_rate"] == 0.0 and empty["error_flag"] is False
    assert empty["window_s"] == 0.0 and empty["output_tok_per_s"] is None


def test_aggregate_reps_median_min_max():
    reps = [
        {"ttft_p50": 0.3, "errors": 1, "error_flag": False},
        {"ttft_p50": 0.1, "errors": 0, "error_flag": True},
        {"ttft_p50": 0.2, "errors": 2, "error_flag": False},
    ]
    agg = aggregate_reps(reps)
    assert agg["ttft_p50"] == {"median": pytest.approx(0.2), "min": 0.1, "max": 0.3}
    assert agg["errors"] == {"median": 1, "min": 0, "max": 2}
    assert agg["error_flag"] is True


def test_aggregate_reps_skips_none():
    reps = [{"tpot_p50": None, "x": None}, {"tpot_p50": 0.2, "x": None}, {"tpot_p50": 0.4, "x": None}]
    agg = aggregate_reps(reps)
    assert agg["tpot_p50"] == {"median": pytest.approx(0.3), "min": 0.2, "max": 0.4}
    assert agg["x"] is None

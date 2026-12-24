import pytest

from bench.client import RequestRecord
from bench.metrics import percentile, request_metrics


def rec(**kw) -> RequestRecord:
    base = dict(
        request_uid="u", item_id="i", phase="perf", concurrency=1, repetition=0, index=0, warmup=False,
        t_send=100.0, chunk_times=[0.5, 0.6, 0.7, 0.8], content="abcd", completion_tokens=4,
        usage_missing=False, t_end=100.9,
    )
    base.update(kw)
    return RequestRecord(**base)


def test_request_metrics_tpot():
    m = request_metrics(rec())
    assert m["ttft"] == 0.5
    assert m["e2e"] == pytest.approx(0.9)
    assert m["tpot"] == pytest.approx(0.1)
    assert m["itl"] == pytest.approx([0.1, 0.1, 0.1])
    assert m["output_tokens"] == 4


def test_request_metrics_usage_missing_fallback():
    m = request_metrics(rec(usage_missing=True, completion_tokens=None, chunk_times=[0.5, 0.7, 0.9]))
    assert m["output_tokens"] == 3
    assert m["tpot"] == pytest.approx(0.2)


def test_request_metrics_uses_usage_tokens_over_chunk_count():
    # server batches several tokens per SSE chunk: usage count is the truth
    m = request_metrics(rec(chunk_times=[0.5, 1.5], completion_tokens=11))
    assert m["output_tokens"] == 11
    assert m["tpot"] == pytest.approx(0.1)


def test_request_metrics_single_token_has_no_tpot():
    m = request_metrics(rec(chunk_times=[0.5], completion_tokens=1))
    assert m["tpot"] is None
    assert m["itl"] == []


def test_request_metrics_all_tokens_in_one_chunk_has_no_tpot():
    # a non-streaming-like server: one chunk carrying many tokens would give a bogus TPOT of 0
    m = request_metrics(rec(chunk_times=[0.5], completion_tokens=10))
    assert m["tpot"] is None


def test_request_metrics_error_is_none():
    assert request_metrics(rec(error="boom")) is None
    assert request_metrics(rec(chunk_times=[], content="")) is None


def test_percentile_linear():
    assert percentile([1, 2, 3, 4], 50) == pytest.approx(2.5)
    assert percentile([1, 2, 3, 4], 95) == pytest.approx(3.85)
    assert percentile([5], 99) == 5.0


def test_request_metrics_reasoning_has_no_tpot():
    m = request_metrics(rec(reasoning_chars=40))
    assert m["tpot"] is None
    assert m["ttft"] == 0.5

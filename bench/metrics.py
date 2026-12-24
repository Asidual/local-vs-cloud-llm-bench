"""Per-request latency metrics derived from a RequestRecord."""

from __future__ import annotations

import numpy as np

from bench.client import RequestRecord, has_reasoning_leak


def request_metrics(r: RequestRecord) -> dict | None:
    """ttft, e2e, tpot, itl, output_tokens for one request; None if it failed or produced no content.

    TPOT is None for reasoning runs or a single chunk. Otherwise it uses the server-reported completion_tokens (a chunk may carry several tokens); when usage is
    missing it falls back to the number of content chunks.
    """
    if r.error or not r.chunk_times:
        return None
    if r.usage_missing or r.completion_tokens is None:
        output_tokens = len(r.chunk_times)
    else:
        output_tokens = r.completion_tokens
    tpot = None
    # usage tokens include reasoning tokens, which never appear as content chunks: TPOT would be skewed
    if output_tokens > 1 and len(r.chunk_times) > 1 and r.reasoning_chars == 0:
        tpot = (r.chunk_times[-1] - r.chunk_times[0]) / (output_tokens - 1)
    itl = [b - a for a, b in zip(r.chunk_times, r.chunk_times[1:])]
    return {
        "ttft": r.chunk_times[0],
        "e2e": r.t_end - r.t_send,
        "tpot": tpot,
        "itl": itl,
        "output_tokens": output_tokens,
    }


def percentile(values, q: float) -> float:
    """q-th percentile (0-100) with numpy's default linear interpolation."""
    return float(np.percentile(values, q))


def _pcts(values: list[float], prefix: str) -> dict:
    """``{prefix_p50, prefix_p95}``; None when there are no values."""
    if not values:
        return {f"{prefix}_p50": None, f"{prefix}_p95": None}
    return {f"{prefix}_p50": percentile(values, 50), f"{prefix}_p95": percentile(values, 95)}


def summarize_level(records: list[RequestRecord]) -> dict:
    """Summary of one (concurrency level, repetition) run over its measured (non-warm-up) records.

    Errored records and reasoning-leak records count toward ``n`` but are excluded from the latency
    percentiles. TPOT percentiles skip requests without a TPOT; ITL percentiles run over all inter-chunk
    gaps of the included requests. A metric without values has ``None`` percentiles. ``window_s`` spans
    first send to last end over all measured records (errored ones included); throughput counts
    completion tokens (chunk count when usage is missing) of successful records only.
    """
    measured = [r for r in records if not r.warmup]
    n = len(measured)
    errors = sum(1 for r in measured if r.error)
    error_rate = errors / n if n else 0.0
    ok = [r for r in measured if not r.error]
    leaks = [r for r in measured if has_reasoning_leak(r)]

    metrics = [m for r in measured if not has_reasoning_leak(r) if (m := request_metrics(r)) is not None]
    tpots = [m["tpot"] for m in metrics if m["tpot"] is not None]
    itls = [gap for m in metrics for gap in m["itl"]]
    tokens = [m["output_tokens"] for m in metrics]

    window_s = max(r.t_end for r in measured) - min(r.t_send for r in measured) if n else 0.0
    ok_tokens = sum(
        r.completion_tokens if (not r.usage_missing and r.completion_tokens is not None) else len(r.chunk_times)
        for r in ok
    )
    return {
        "n": n,
        "errors": errors,
        "error_rate": error_rate,
        "error_flag": error_rate > 0.01,
        **_pcts([m["ttft"] for m in metrics], "ttft"),
        **_pcts(tpots, "tpot"),
        **_pcts(itls, "itl"),
        **_pcts([m["e2e"] for m in metrics], "e2e"),
        "output_tokens_mean": float(np.mean(tokens)) if tokens else None,
        "output_tokens_min": min(tokens) if tokens else None,
        "window_s": window_s,
        "output_tok_per_s": ok_tokens / window_s if window_s > 0 else None,
        "req_per_s": len(ok) / window_s if window_s > 0 else None,
        "usage_missing_count": sum(1 for r in measured if r.usage_missing),
        "reasoning_leak_count": len(leaks),
    }


def aggregate_reps(level_summaries: list[dict]) -> dict:
    """Combine the summaries of repeated runs of one level.

    Numeric keys become ``{"median", "min", "max"}`` over the repetitions (None values skipped; None when
    every repetition is None). Boolean keys (e.g. ``error_flag``) become ``any(...)``.
    """
    out: dict = {}
    for key in level_summaries[0] if level_summaries else []:
        values = [s[key] for s in level_summaries if s.get(key) is not None]
        if values and all(isinstance(v, bool) for v in values):
            out[key] = any(values)
        elif not values:
            out[key] = None
        else:
            out[key] = {"median": float(np.median(values)), "min": min(values), "max": max(values)}
    return out

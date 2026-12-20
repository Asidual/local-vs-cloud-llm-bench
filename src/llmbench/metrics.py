"""Per-request records and the statistics computed from them.

All times are seconds from ``time.perf_counter``; summaries report milliseconds.

Definitions used throughout the project:

- TTFT (time to first token): request sent -> first content chunk received.
- TPOT (time per output token): (last chunk - first chunk) / (output tokens - 1), per request.
  This is the decode speed one user sees after the first token.
- ITL (inter-token latency): every gap between consecutive content chunks, over all
  requests. With llama.cpp and Ollama one chunk carries one token; servers that batch
  several tokens per chunk make ITL coarser, which TPOT is not affected by.
- E2E: request sent -> last chunk received.
- Output throughput: all output tokens of a level / wall time of the level.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RequestResult:
    prompt_id: str
    t_start: float
    t_first: float | None = None
    t_end: float | None = None
    chunk_times: list[float] = field(default_factory=list)
    output_tokens: int = 0
    prompt_tokens: int | None = None
    tokens_from_usage: bool = False
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.t_first is not None and self.output_tokens > 0

    @property
    def ttft(self) -> float | None:
        return None if self.t_first is None else self.t_first - self.t_start

    @property
    def e2e(self) -> float | None:
        return None if self.t_end is None else self.t_end - self.t_start

    @property
    def tpot(self) -> float | None:
        if self.t_first is None or self.t_end is None or self.output_tokens < 2:
            return None
        return (self.t_end - self.t_first) / (self.output_tokens - 1)

    def inter_chunk_gaps(self) -> list[float]:
        t = self.chunk_times
        return [b - a for a, b in zip(t, t[1:])]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # Times relative to the request start: smaller files, easier to read.
        base = self.t_start
        d["chunk_times"] = [round(x - base, 6) for x in self.chunk_times]
        for key in ("t_first", "t_end"):
            if d[key] is not None:
                d[key] = round(d[key] - base, 6)
        d["t_start"] = 0.0
        return d


def percentile(values: list[float], q: float) -> float | None:
    """Linear-interpolated percentile (numpy's default method), q in [0, 100]."""
    if not values:
        return None
    if not 0 <= q <= 100:
        raise ValueError(f"q must be in [0, 100], got {q}")
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * q / 100
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _dist_ms(values: list[float]) -> dict[str, float | None]:
    def ms(x: float | None) -> float | None:
        return None if x is None else round(x * 1000, 2)

    return {
        "p50": ms(percentile(values, 50)),
        "p95": ms(percentile(values, 95)),
        "mean": ms(sum(values) / len(values)) if values else None,
        "n": len(values),
    }


def summarize(results: list[RequestResult], concurrency: int, wall_s: float) -> dict[str, Any]:
    """Summary of one concurrency level."""
    ok = [r for r in results if r.ok]
    ttft = [r.ttft for r in ok if r.ttft is not None]
    tpot = [r.tpot for r in ok if r.tpot is not None]
    e2e = [r.e2e for r in ok if r.e2e is not None]
    itl = [g for r in ok for g in r.inter_chunk_gaps()]
    out_tokens = sum(r.output_tokens for r in ok)
    tpot_p50 = percentile(tpot, 50)
    return {
        "concurrency": concurrency,
        "requests": len(results),
        "errors": len(results) - len(ok),
        "error_samples": sorted({r.error for r in results if r.error})[:3],
        "wall_s": round(wall_s, 3),
        "output_tokens": out_tokens,
        "tokens_from_usage": all(r.tokens_from_usage for r in ok) if ok else False,
        "ttft_ms": _dist_ms(ttft),
        "tpot_ms": _dist_ms(tpot),
        "itl_ms": _dist_ms(itl),
        "e2e_ms": _dist_ms(e2e),
        "output_tok_per_s": round(out_tokens / wall_s, 2) if wall_s > 0 else None,
        "per_user_tok_per_s_p50": round(1 / tpot_p50, 2) if tpot_p50 else None,
        "requests_per_s": round(len(ok) / wall_s, 3) if wall_s > 0 else None,
    }

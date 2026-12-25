"""Capacity within a chat SLO: how many users at once a setup serves while every one is served well.

A level passes when, in every repeat of the setup, TTFT p95, TPOT p50 and the error count are
within the SLO. The capacity is the largest concurrency reached without a failing level: a level
that passes above a failing one is shown and flagged, but does not count, because a team cannot
rely on a load that only works if it happens to be exactly that size.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from llmbench.report import group_runs, setup_label


@dataclass(frozen=True)
class Slo:
    ttft_p95_ms: float = 1000
    tpot_p50_ms: float = 100
    max_errors: int = 0

    def describe(self) -> str:
        return (f"TTFT p95 ≤ {self.ttft_p95_ms:g} ms, TPOT p50 ≤ {self.tpot_p50_ms:g} ms "
                f"(≥ {1000 / self.tpot_p50_ms:g} tok/s per user), errors ≤ {self.max_errors}, "
                "in every repeat")


def load_slo(path: Path) -> Slo:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Slo)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"{path}: unknown keys {unknown}; expected {sorted(known)}")
    return Slo(**data)


def check_level(summary: dict[str, Any], slo: Slo) -> list[str]:
    """The SLO conditions a level's summary misses; empty when it passes."""
    fails = []
    ttft = summary["ttft_ms"]["p95"]
    tpot = summary["tpot_ms"]["p50"]
    if ttft is None or ttft > slo.ttft_p95_ms:
        fails.append(f"TTFT p95 {_ms(ttft)} > {slo.ttft_p95_ms:,.0f}")
    if tpot is None or tpot > slo.tpot_p50_ms:
        fails.append(f"TPOT p50 {_ms(tpot)} > {slo.tpot_p50_ms:,.0f}")
    if summary["errors"] > slo.max_errors:
        fails.append(f"{summary['errors']} errors > {slo.max_errors}")
    return fails


def _ms(x: float | None) -> str:
    return "n/a" if x is None else f"{x:,.0f} ms"


def capacity(runs: list[dict[str, Any]], slo: Slo) -> list[dict[str, Any]]:
    out = []
    for group in group_runs(runs):
        by_c: dict[int, list[dict]] = {}
        for r in group:
            for lv in r["levels"]:
                by_c.setdefault(lv["summary"]["concurrency"], []).append(lv["summary"])
        levels, cap, failed = [], 0, False
        for c in sorted(by_c):
            sums = by_c[c]
            fails = []
            for s in sums:
                fails += [f for f in check_level(s, slo) if f not in fails]
            if len(sums) < len(group):
                fails.append(f"measured in {len(sums)} of {len(group)} runs")
            passes = not fails
            levels.append({
                "concurrency": c, "runs": len(sums), "passes": passes, "fails": fails,
                "above_failure": failed,
                "worst_ttft_p95_ms": _worst([s["ttft_ms"]["p95"] for s in sums]),
                "worst_tpot_p50_ms": _worst([s["tpot_ms"]["p50"] for s in sums]),
                "errors": sum(s["errors"] for s in sums),
                "requests": sum(s["requests"] for s in sums),
            })
            if passes and not failed:
                cap = c
            failed = failed or not passes
        out.append({"target": group[0]["target"], "label": setup_label(group[0]),
                    "runs": len(group), "capacity": cap,
                    "levels": levels})
    return out


def _worst(values: list[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return max(vals) if vals else None


def render_capacity(runs: list[dict[str, Any]], slo: Slo) -> str:
    parts = [f"**SLO**: {slo.describe()}."]
    for setup in capacity(runs, slo):
        t = setup["target"]
        parts.append(f"\n**{setup['label']}**: capacity {setup['capacity']} "
                     f"({t.get('runtime', '')} {t.get('quant', '')}, {setup['runs']} run(s))\n")
        parts.append("| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |")
        parts.append("|---|---|---|---|---|---|")
        for lv in setup["levels"]:
            if lv["passes"]:
                verdict = "pass" + (" (above a failing level, not counted)" if lv["above_failure"] else "")
            else:
                verdict = "fail: " + "; ".join(lv["fails"])
            parts.append(
                f"| {lv['concurrency']} | {lv['runs']} | {_num(lv['worst_ttft_p95_ms'])} | "
                f"{_num(lv['worst_tpot_p50_ms'], 1)} | {lv['errors']}/{lv['requests']} | {verdict} |")
    return "\n".join(parts) + "\n"


def _num(x: float | None, digits: int = 0) -> str:
    return "–" if x is None else f"{x:,.{digits}f}"

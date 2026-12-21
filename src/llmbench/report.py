"""Markdown tables from run files: repeats of one setup grouped, median and range per level."""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any, Callable


def load_runs(paths: list[Path]) -> list[dict[str, Any]]:
    runs = []
    for p in paths:
        run = json.loads(p.read_text(encoding="utf-8"))
        run["_path"] = str(p)
        runs.append(run)
    return runs


def group_key(run: dict[str, Any]) -> tuple:
    """Runs are repeats of one setup only if everything that shapes the numbers matches."""
    t, p, h = run["target"], run["params"], run["host"]
    return (
        t["name"], t.get("server_cmd", ""), p["prompt_set_sha256"], p["max_tokens"],
        p["temperature"], h.get("cpu"), tuple(g.get("name") for g in h.get("gpus", [])),
    )


def group_runs(runs: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: dict[tuple, list[dict[str, Any]]] = {}
    for r in runs:
        groups.setdefault(group_key(r), []).append(r)
    return list(groups.values())


METRICS: dict[str, Callable[[dict], Any]] = {
    "ttft_p50_ms": lambda s: s["ttft_ms"]["p50"],
    "ttft_p95_ms": lambda s: s["ttft_ms"]["p95"],
    "tpot_p50_ms": lambda s: s["tpot_ms"]["p50"],
    "tpot_p95_ms": lambda s: s["tpot_ms"]["p95"],
    "per_user_tok_per_s": lambda s: s["per_user_tok_per_s_p50"],
    "output_tok_per_s": lambda s: s["output_tok_per_s"],
    "gpu_mem_peak_mib": lambda s: s.get("gpu_mem_peak_mib"),
    "j_per_token": lambda s: s.get("gpu_j_per_output_token"),
}

THROTTLE_DROP = 0.15  # median SM clock this far below the level's maximum: likely throttling


def _stat(values: list[Any]) -> dict[str, Any] | None:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {"median": statistics.median(vals), "min": min(vals), "max": max(vals)}


def aggregate(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One entry per setup: its target, number of runs, and per-level medians and ranges."""
    out = []
    for group in group_runs(runs):
        by_c: dict[int, list[dict]] = {}
        for r in group:
            for lv in r["levels"]:
                by_c.setdefault(lv["summary"]["concurrency"], []).append(lv["summary"])
        levels = []
        for c in sorted(by_c):
            sums = by_c[c]
            entry: dict[str, Any] = {
                "concurrency": c,
                "n": len(sums),
                "requests": sum(s["requests"] for s in sums),
                "errors": sum(s["errors"] for s in sums),
            }
            for key, get in METRICS.items():
                entry[key] = _stat([get(s) for s in sums])
            levels.append(entry)
        out.append({"target": group[0]["target"], "runs": len(group),
                    "run_ids": [r["run_id"] for r in group], "levels": levels})
    return out


def _num(x: Any, digits: int) -> str:
    return f"{x:,.{digits}f}"


def _cell(stat: dict[str, Any] | None, digits: int = 0) -> str:
    if stat is None:
        return "–"
    med = _num(stat["median"], digits)
    if stat["min"] == stat["max"]:
        return med
    return f"{med} ({_num(stat['min'], digits)}–{_num(stat['max'], digits)})"


COLUMNS = [
    "Target", "Runtime", "Quant", "Conc.", "Runs", "TTFT p50 (ms)", "TTFT p95 (ms)",
    "TPOT p50 (ms)", "TPOT p95 (ms)", "Per-user tok/s", "Total tok/s",
    "Peak VRAM (MiB)", "J/token", "Errors",
]


def table(runs: list[dict[str, Any]]) -> str:
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for setup in aggregate(runs):
        t = setup["target"]
        for lv in setup["levels"]:
            row = [
                t["name"], t.get("runtime", ""), t.get("quant", ""), str(lv["concurrency"]),
                str(lv["n"]),
                _cell(lv["ttft_p50_ms"]), _cell(lv["ttft_p95_ms"]),
                _cell(lv["tpot_p50_ms"], 1), _cell(lv["tpot_p95_ms"], 1),
                _cell(lv["per_user_tok_per_s"], 1), _cell(lv["output_tok_per_s"], 1),
                _cell(lv["gpu_mem_peak_mib"]), _cell(lv["j_per_token"], 2),
                f"{lv['errors']}/{lv['requests']}",
            ]
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def warnings(runs: list[dict[str, Any]]) -> list[str]:
    out = []
    if len({r["params"]["prompt_set_sha256"] for r in runs}) > 1:
        out.append("Runs use different prompt sets: their numbers are not comparable.")
    for key in ("max_tokens", "temperature"):
        vals = {r["params"][key] for r in runs}
        if len(vals) > 1:
            out.append(f"Runs differ in {key}: {sorted(vals)}.")
    hosts = {(r["host"].get("cpu"), tuple(g["name"] for g in r["host"].get("gpus", []))) for r in runs}
    if len(hosts) > 1:
        out.append("Runs come from different machines.")
    for setup in aggregate(runs):
        for lv in setup["levels"]:
            if lv["n"] < setup["runs"]:
                out.append(f"{setup['target']['name']} c={lv['concurrency']}: in {lv['n']} of "
                           f"{setup['runs']} runs only.")
    for r in runs:
        if r["git"].get("dirty"):
            out.append(f"{r['run_id']}: run from uncommitted code.")
        for level in r["levels"]:
            s = level["summary"]
            if s["errors"]:
                out.append(f"{r['run_id']} c={s['concurrency']}: {s['errors']} failed requests, "
                           f"e.g. {s['error_samples'][:1]}")
            if not s["tokens_from_usage"]:
                out.append(f"{r['run_id']} c={s['concurrency']}: no usage block, "
                           "tokens counted as stream chunks.")
            top, med = s.get("gpu_sm_clock_max_mhz"), s.get("gpu_sm_clock_median_mhz")
            if top and med is not None and med < (1 - THROTTLE_DROP) * top:
                out.append(f"{r['run_id']} c={s['concurrency']}: median SM clock {med} MHz is "
                           f"{1 - med / top:.0%} below its maximum {top} MHz, likely throttling.")
    return out


def render(runs: list[dict[str, Any]]) -> str:
    parts = [table(runs)]
    if any(s["runs"] > 1 for s in aggregate(runs)):
        parts.append("\nRepeated setups: median of the runs, (min–max) when they differ.")
    w = warnings(runs)
    if w:
        parts.append("\n**Warnings**\n\n" + "\n".join(f"- {x}" for x in w))
    hosts = {json.dumps({k: r["host"].get(k) for k in ("cpu", "ram_gib", "gpus")}, sort_keys=True)
             for r in runs}
    parts.append("\n**Host**\n\n" + "\n".join(f"- `{h}`" for h in sorted(hosts)))
    return "\n".join(parts) + "\n"

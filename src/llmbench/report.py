"""Markdown table from one or more run files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_runs(paths: list[Path]) -> list[dict[str, Any]]:
    runs = []
    for p in paths:
        run = json.loads(p.read_text(encoding="utf-8"))
        run["_path"] = str(p)
        runs.append(run)
    return runs


def _fmt(x: Any, digits: int = 0) -> str:
    if x is None:
        return "–"
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return f"{x:,.{digits}f}"
    return str(x)


COLUMNS = [
    "Target", "Runtime", "Quant", "Conc.", "TTFT p50 (ms)", "TTFT p95 (ms)",
    "TPOT p50 (ms)", "TPOT p95 (ms)", "Per-user tok/s", "Total tok/s",
    "Peak VRAM (MiB)", "Errors",
]


def table(runs: list[dict[str, Any]]) -> str:
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for run in runs:
        t = run["target"]
        for level in run["levels"]:
            s = level["summary"]
            row = [
                t["name"], t.get("runtime", ""), t.get("quant", ""), str(s["concurrency"]),
                _fmt(s["ttft_ms"]["p50"]), _fmt(s["ttft_ms"]["p95"]),
                _fmt(s["tpot_ms"]["p50"], 1), _fmt(s["tpot_ms"]["p95"], 1),
                _fmt(s["per_user_tok_per_s_p50"], 1), _fmt(s["output_tok_per_s"], 1),
                _fmt(s.get("gpu_mem_peak_mib")),
                f"{s['errors']}/{s['requests']}",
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
    return out


def render(runs: list[dict[str, Any]]) -> str:
    parts = [table(runs)]
    w = warnings(runs)
    if w:
        parts.append("\n**Warnings**\n\n" + "\n".join(f"- {x}" for x in w))
    hosts = {json.dumps({k: r["host"].get(k) for k in ("cpu", "ram_gib", "gpus")}, sort_keys=True)
             for r in runs}
    parts.append("\n**Host**\n\n" + "\n".join(f"- `{h}`" for h in sorted(hosts)))
    return "\n".join(parts) + "\n"

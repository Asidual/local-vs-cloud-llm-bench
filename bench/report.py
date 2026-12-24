"""Build ``results.md``, ``summary.csv`` and the charts from the latest complete run of every config.

A run is complete when its directory ``<config id>__<UTC start>`` contains ``summary.json`` (the runner writes
it last). Incomplete runs are ignored, and so are older complete runs of the same config. Everything is
regenerated from scratch on every call; nothing is merged with earlier output.

Units: scoring and the run files use 0-1 for EM/F1 and seconds for latency; the report shows EM/F1 (and their
confidence intervals and differences) in percentage points, TTFT/E2E in seconds, TPOT in milliseconds.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator, ScalarFormatter

from bench.scoring import paired_bootstrap_diff, passes_bar

NA = "n/a"
QUANTIZATION = "quantization"
CROSS_ENGINE = "engine/provider effect"
PASS_CROSS_ENGINE = "n/a (cross-engine)"
PASS_MARGIN_PP = 2.0  # the pass bar: F1 within 2.0 points of the reference
HEADLINE_LEVEL = 1  # TTFT/TPOT column of the compact table
THROUGHPUT_LEVELS = (1, 8, 32)  # throughput columns of the compact table

# Latency keys are stored in seconds; the unit goes into the summary.csv column name.
LATENCY_KEYS = ("ttft_p50", "ttft_p95", "tpot_p50", "tpot_p95", "itl_p50", "itl_p95", "e2e_p50", "e2e_p95")
RATE_KEYS = ("output_tok_per_s", "req_per_s")
STATS = ("median", "min", "max")

# Categorical palette (light surface #ffffff), fixed order; a config keeps its colour whatever else is plotted.
PALETTE = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "*")
KNOWN_ORDER = ("local-llamacpp-bf16", "local-llamacpp-q8", "local-llamacpp-q4", "local-ollama-q4")
SURFACE, TEXT, TEXT_MUTED, GRID = "#ffffff", "#191919", "#666666", "#e3e3e3"

CHARTS = (
    "ttft_p95_vs_concurrency",
    "tpot_p95_vs_concurrency",
    "throughput_vs_concurrency",
    "quality_f1",
)


@dataclass
class Run:
    config_id: str
    run_id: str
    path: Path
    summary: dict
    meta: dict
    quality: dict | None
    perf: dict | None
    memory: dict | None
    levels: list[int] = field(default_factory=list)


# --------------------------------------------------------------------------- loading


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _load_run(path: Path) -> Run | None:
    summary = _read_json(path / "summary.json")
    if summary is None:
        return None  # missing or unreadable: incomplete by definition
    config_id = summary.get("config_id") or path.name.rsplit("__", 1)[0]
    perf = _read_json(path / "perf_summary.json")
    return Run(
        config_id=config_id,
        run_id=summary.get("run_id") or path.name,
        path=path,
        summary=summary,
        meta=_read_json(path / "meta.json") or {},
        quality=_read_json(path / "quality_summary.json"),
        perf=perf,
        memory=_read_json(path / "memory.json"),
        levels=sorted(int(level) for level in perf) if perf else [],
    )


def load_latest_runs(results_root: Path) -> dict[str, Run]:
    """Latest complete run per config id; "latest" is by the UTC timestamp in the directory name."""
    latest: dict[str, tuple[str, Run]] = {}
    for path in Path(results_root).iterdir():
        if not path.is_dir() or "__" not in path.name:
            continue
        run = _load_run(path)
        if run is None:
            continue
        stamp = path.name.rsplit("__", 1)[1]
        if run.config_id not in latest or stamp > latest[run.config_id][0]:
            latest[run.config_id] = (stamp, run)
    return {config_id: run for config_id, (_, run) in sorted(latest.items())}


# --------------------------------------------------------------------------- numbers


def _stat(run: Run, level: int, key: str, stat: str = "median"):
    """One aggregate value of a perf level; None when the run, level or key is missing or empty."""
    entry = (run.perf or {}).get(str(level), {}).get("aggregate", {}).get(key)
    return entry.get(stat) if isinstance(entry, dict) else None


def _flag(run: Run, level: int, key: str) -> bool:
    return bool((run.perf or {}).get(str(level), {}).get("aggregate", {}).get(key))


def _sampler_usable(block: object) -> bool:
    """False for a sampler result that carries no measurement: source ``none``, zero samples, or any error.

    A sampler that failed to start (e.g. no performance counters) reports zeros and ``errors >= 1``, which
    would otherwise read as a plausible, wrong footprint. Keys a block does not have are not held against it.
    """
    if not isinstance(block, dict):
        return False
    return block.get("source") != "none" and block.get("samples") != 0 and not block.get("errors")


def _prelaunch_baseline(memory: dict) -> float | None:
    prelaunch = memory.get("prelaunch")
    if not isinstance(prelaunch, dict):
        return None
    # current shape {"prelaunch_baseline_mb", "sampler": {...}}; older shape: the sampler result itself
    if not _sampler_usable(prelaunch.get("sampler") if isinstance(prelaunch.get("sampler"), dict) else prelaunch):
        return None
    for source in (prelaunch, prelaunch.get("sampler") or {}):
        for key in ("baseline_mb", "prelaunch_baseline_mb"):
            if isinstance(source.get(key), (int, float)):
                return float(source[key])
    return None


def _footprints(run: Run) -> dict[int, float | None]:
    """Per level: peak adapter memory during the level minus the baseline taken before the engine launched.

    None when memory was not measured: no memory.json, no prelaunch baseline, or a sampler (prelaunch or
    level) that is ``none``, took no samples or recorded errors.
    """
    memory = run.memory or {}
    baseline = _prelaunch_baseline(memory)
    out: dict[int, float | None] = {}
    for level in run.levels:
        entry = (memory.get("levels") or {}).get(str(level)) or {}
        peak = entry.get("peak_mb")
        if baseline is None or not _sampler_usable(entry) or not isinstance(peak, (int, float)):
            out[level] = None
        else:
            out[level] = float(peak) - baseline
    return out


def _engine(run: Run) -> str | None:
    return (run.meta.get("config") or {}).get("engine")


def _comparison(run: Run, ref: Run) -> str:
    """"quantization" only when both ran on the same (known) engine, else "engine/provider effect"."""
    engine = _engine(run)
    return QUANTIZATION if engine is not None and engine == _engine(ref) else CROSS_ENGINE


def _quality_block(run: Run, ref: Run | None, reference_id: str) -> dict:
    """Quality columns of one config, in percentage points; diff columns are filled when a reference exists.

    The pass bar is a quantization-loss criterion: it is applied only when the config runs on the reference's
    engine. Other engines and providers get the difference and its CI but no verdict.
    """
    block: dict = {}
    q = run.quality
    if not q:
        return block
    block.update(
        quality_n=q["n"],
        em=q["em"]["mean"] * 100, em_ci_low=q["em"]["ci_low"] * 100, em_ci_high=q["em"]["ci_high"] * 100,
        f1=q["f1"]["mean"] * 100, f1_ci_low=q["f1"]["ci_low"] * 100, f1_ci_high=q["f1"]["ci_high"] * 100,
        quality_errors=q.get("errors"),
    )
    if run.config_id == reference_id:
        block["comparison"] = "reference"
        block["passes_bar"] = "ref"
        return block
    if ref is None or not ref.quality:
        block["comparison"] = NA
        block["passes_bar"] = NA
        return block

    mine, theirs = q["per_item"], ref.quality["per_item"]
    common = sorted(set(mine) & set(theirs))
    if not common or (len(common) < len(mine) and len(common) < len(theirs)):
        raise ValueError(
            f"cannot pair quality results of {run.config_id!r} ({len(mine)} items) with reference "
            f"{reference_id!r} ({len(theirs)} items): only {len(common)} item IDs in common; "
            "the two runs did not use the same quality item list"
        )
    mean, low, high = paired_bootstrap_diff([mine[i]["f1"] for i in common], [theirs[i]["f1"] for i in common])
    mean, low, high = mean * 100, low * 100, high * 100
    comparison = _comparison(run, ref)
    if comparison == QUANTIZATION:
        verdict = "yes" if passes_bar(mean, low) else "no"
    else:
        verdict = PASS_CROSS_ENGINE
    block.update(
        f1_diff_vs_ref=mean, f1_diff_ci_low=low, f1_diff_ci_high=high, n_paired=len(common),
        comparison=comparison, passes_bar=verdict,
    )
    return block


# --------------------------------------------------------------------------- summary.csv


def _perf_columns() -> list[str]:
    cols: list[str] = []
    for key in LATENCY_KEYS:
        cols += [f"{key}_s_{stat}" for stat in STATS]
    for key in RATE_KEYS:
        cols += [f"{key}_{stat}" for stat in STATS]
    return cols


CSV_COLUMNS = [
    "config_id", "run_id", "concurrency", *_perf_columns(),
    "error_flag", "error_rate_median", "usage_missing_count_max", "gpu_mem_peak_delta_mb",
    "quality_n", "quality_errors", "em", "em_ci_low", "em_ci_high", "f1", "f1_ci_low", "f1_ci_high",
    "f1_diff_vs_ref", "f1_diff_ci_low", "f1_diff_ci_high", "n_paired", "comparison", "passes_bar",
]


def _csv_rows(runs: dict[str, Run], quality: dict[str, dict]) -> list[dict]:
    rows: list[dict] = []
    for config_id, run in runs.items():
        base = {"config_id": config_id, "run_id": run.run_id, **quality[config_id]}
        if not run.levels:  # quality-only run: keep its quality columns in one row
            rows.append(base)
            continue
        footprints = _footprints(run)
        for level in run.levels:
            row = {**base, "concurrency": level}
            for key in LATENCY_KEYS:
                for stat in STATS:
                    row[f"{key}_s_{stat}"] = _stat(run, level, key, stat)
            for key in RATE_KEYS:
                for stat in STATS:
                    row[f"{key}_{stat}"] = _stat(run, level, key, stat)
            row["error_flag"] = _flag(run, level, "error_flag")
            row["error_rate_median"] = _stat(run, level, "error_rate")
            row["usage_missing_count_max"] = _stat(run, level, "usage_missing_count", "max")
            row["gpu_mem_peak_delta_mb"] = footprints[level]
            rows.append(row)
    return rows


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n", restval="")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})


# --------------------------------------------------------------------------- results.md


def _num(value, digits: int = 1, signed: bool = False) -> str:
    if value is None:
        return NA
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def _cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return lines


def _ci_text(mean, low, high, signed: bool = False) -> str:
    if mean is None:
        return NA
    return f"{_num(mean, 1, signed)} [{_num(low, 1, signed)}, {_num(high, 1, signed)}]"


def _ms(seconds):
    return None if seconds is None else seconds * 1000


def _compact_rows(runs: dict[str, Run], quality: dict[str, dict]) -> list[list[str]]:
    rows = []
    for config_id, run in runs.items():
        q = quality[config_id]
        footprints = [v for v in _footprints(run).values() if v is not None]
        diff = _ci_text(q.get("f1_diff_vs_ref"), q.get("f1_diff_ci_low"), q.get("f1_diff_ci_high"), signed=True)
        if q.get("passes_bar") == "ref":
            diff = "ref"
        rows.append([
            config_id,
            _ci_text(q.get("f1"), q.get("f1_ci_low"), q.get("f1_ci_high")),
            diff,
            q.get("comparison", NA),
            q.get("passes_bar", NA),
            _num(_stat(run, HEADLINE_LEVEL, "ttft_p95"), 2),
            _num(_ms(_stat(run, HEADLINE_LEVEL, "tpot_p95")), 1),
            *[_num(_stat(run, level, "output_tok_per_s"), 1) for level in THROUGHPUT_LEVELS],
            f"{max(footprints):.0f}" if footprints else NA,
        ])
    return rows


def _meta_rows(runs: dict[str, Run]) -> list[list[str]]:
    rows = []
    for config_id, run in runs.items():
        meta = run.meta
        cfg = meta.get("config") or {}
        version = next((ln.strip() for ln in (meta.get("engine_version") or "").splitlines() if ln.strip()), None)
        sha = meta.get("model_sha256")
        git = meta.get("harness_git_sha")
        git_text = NA if not git else git[:8] + ("+dirty" if meta.get("harness_dirty") else "")
        date = run.summary.get("started_utc") or NA
        rows.append([
            config_id, cfg.get("engine") or NA, version or NA, sha[:12] if sha else NA, git_text,
            date[:10] if date != NA else NA, ", ".join(run.summary.get("phases") or []) or NA, run.run_id,
        ])
    return rows


def _footnotes(runs: dict[str, Run], quality_by_cfg: dict[str, dict], reference_id: str) -> list[str]:
    notes: list[str] = []
    if reference_id not in runs:
        notes.append(
            f"Reference config `{reference_id}` has no complete run: quality differences and the pass column "
            "are not available."
        )
    cross = [c for c in runs if quality_by_cfg.get(c, {}).get("comparison") == CROSS_ENGINE]
    if cross:
        notes.append(
            f"Comparison: `quantization` = same engine as the reference, same prompts, so the difference is the "
            f"quantization loss and the pass bar applies. `engine/provider effect` = a different engine or "
            f"provider ({', '.join(cross)}); its difference mixes engine/provider behaviour with any model "
            "difference, is not quantization loss, and gets no pass verdict (`n/a (cross-engine)`)."
        )
    natural = [c for c, r in runs.items() if r.perf and "ignore_eos" not in ((r.meta.get("config") or {})
               .get("perf_extra_body") or {})]
    if natural:
        notes.append(
            "Natural output length (the backend could not be forced to a fixed output length, so its "
            "throughput and TPOT are not comparable with forced-length runs): " + ", ".join(natural) + "."
        )
    missing = [
        c for c, r in runs.items()
        if (r.quality or {}).get("usage_missing_count") or any(_stat(r, lv, "usage_missing_count", "max") for lv in r.levels)
    ]
    if missing:
        notes.append(
            "`usage_missing`: the server sent no token usage for some requests, so output tokens were counted "
            "as streamed chunks (may undercount): " + ", ".join(missing) + "."
        )
    flagged = [
        c for c, r in runs.items()
        if (r.quality or {}).get("errors") or any(_flag(r, lv, "error_flag") for lv in r.levels)
    ]
    if flagged:
        notes.append(
            "Errors: request errors above 1% in a perf level or any errored quality request (scored 0): "
            + ", ".join(flagged) + "."
        )
    smoke = [c for c, r in runs.items() if r.summary.get("limit") is not None]
    if smoke:
        notes.append("Smoke run (`--limit` set), not a publishable result: " + ", ".join(smoke) + ".")
    partial = [c for c, r in runs.items() if r.quality is None or r.perf is None]
    if partial:
        notes.append("Only one phase was run (missing columns show n/a): " + ", ".join(partial) + ".")
    return notes


def _results_md(runs: dict[str, Run], quality: dict[str, dict], reference_id: str) -> str:
    lines = [
        "# Results",
        "",
        "Generated by `bench report` from the latest complete run of each config; do not edit by hand.",
        "",
        "## Summary",
        "",
        *_table(
            [
                "Config", "F1 [95% CI]", f"Δ F1 vs {reference_id} [95% CI]", "Comparison", "Pass bar",
                f"TTFT p95 @{HEADLINE_LEVEL} (s)", f"TPOT p95 @{HEADLINE_LEVEL} (ms)",
                *[f"Output tok/s @{level}" for level in THROUGHPUT_LEVELS],
                "Peak GPU mem. delta (adapter-wide, MB)",
            ],
            _compact_rows(runs, quality),
        ),
        "",
        "F1 and differences in percentage points on 0-100; CIs are 95% percentile bootstrap (10,000 resamples), "
        "the difference is a paired bootstrap over the item IDs both runs answered. Pass bar (quantization rows "
        "only): difference >= -2.0 and CI lower bound > -3.0. Latency and throughput are medians over repetitions. Memory is the peak "
        "adapter-wide GPU counter (dedicated + shared, all adapters) minus the value measured before the engine "
        "launched, maximum over concurrency levels; other processes using the GPU inflate it. n/a: memory was not "
        "measured, or its sampler recorded errors or no samples.",
        "",
        "## Run metadata",
        "",
        *_table(
            ["Config", "Engine", "Engine version", "Model sha256 (prefix)", "Harness commit", "Date (UTC)",
             "Phases", "Run id"],
            _meta_rows(runs),
        ),
        "",
    ]
    notes = _footnotes(runs, quality, reference_id)
    if notes:
        lines += ["## Notes", "", *[f"- {n}" for n in notes], ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- charts


def _slots(config_ids: list[str]) -> dict[str, int]:
    """Fixed slot per config: known configs keep theirs whether or not the others are present."""
    slots = {c: KNOWN_ORDER.index(c) for c in config_ids if c in KNOWN_ORDER}
    taken = len(KNOWN_ORDER)
    for config_id in sorted(c for c in config_ids if c not in slots):
        slots[config_id] = taken
        taken += 1
    if slots and max(slots.values()) >= len(PALETTE):
        raise ValueError(f"at most {len(PALETTE)} configs can be charted with distinct colours, got {len(config_ids)}")
    return slots


def _style_axes(ax, fig_title: str) -> None:
    ax.set_facecolor(SURFACE)
    ax.set_title(fig_title, loc="left", color=TEXT, fontsize=11, fontweight="bold")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT_MUTED, labelsize=9)
    ax.xaxis.label.set_color(TEXT_MUTED)
    ax.yaxis.label.set_color(TEXT_MUTED)


def _save(fig: Figure, png: Path, footer: str) -> None:
    fig.text(0.01, 0.01, footer, fontsize=7.5, color=TEXT_MUTED, ha="left", va="bottom")
    fig.savefig(png, dpi=150, facecolor=SURFACE)


def _line_chart(
    runs: dict[str, Run], slots: dict[str, int], out: Path, *, name: str, key: str, scale: float, unit: str,
    title: str, ylabel: str,
) -> bool:
    """Median per concurrency level with min-max whiskers over repetitions; False when nothing to plot."""
    series: dict[str, list[tuple[int, float, float, float]]] = {}
    for config_id, run in runs.items():
        points = []
        for level in run.levels:
            median, low, high = (_stat(run, level, key, s) for s in STATS)
            if median is not None:
                points.append((level, median * scale, low * scale, high * scale))
        if points:
            series[config_id] = points
    if not series:
        return False

    _write_csv(
        out / f"{name}.csv", ["config_id", "concurrency", "median", "min", "max", "unit"],
        [{"config_id": c, "concurrency": lv, "median": m, "min": lo, "max": hi, "unit": unit}
         for c, pts in series.items() for lv, m, lo, hi in pts],
    )

    fig = Figure(figsize=(7, 4.4), facecolor=SURFACE)
    ax = fig.add_axes((0.11, 0.17, 0.86, 0.69))
    _style_axes(ax, title)
    ordered = sorted(series, key=slots.__getitem__)
    for i, config_id in enumerate(ordered):
        pts = series[config_id]
        dodge = 2 ** ((i - (len(ordered) - 1) / 2) * 0.07)  # keeps whiskers of different configs apart
        x = [lv * dodge for lv, *_ in pts]
        y = [m for _, m, _, _ in pts]
        yerr = [[m - lo for _, m, lo, _ in pts], [hi - m for _, m, _, hi in pts]]
        slot = slots[config_id]
        ax.errorbar(
            x, y, yerr=yerr, color=PALETTE[slot], marker=MARKERS[slot], markersize=7, markeredgecolor=SURFACE,
            markeredgewidth=1.5, linewidth=2, elinewidth=1.5, capsize=3, label=config_id,
        )
    levels = sorted({lv for pts in series.values() for lv, *_ in pts})
    ax.set_xscale("log", base=2)
    ax.set_xticks(levels)
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(min(levels) / 1.4, max(levels) * 1.4)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Concurrent requests (log2 scale)")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if len(ordered) > 1:
        ax.legend(frameon=False, fontsize=8.5, labelcolor=TEXT, loc="best")
    _save(fig, out / f"{name}.png", "Dots: median over repetitions; whiskers: min-max. "
          "x positions of configs are offset slightly for legibility; exact values in the CSV.")
    return True


def _quality_chart(runs: dict[str, Run], quality: dict[str, dict], slots: dict[str, int], out: Path,
                   reference_id: str) -> bool:
    rows = [(c, quality[c]) for c in sorted(runs, key=slots.__getitem__) if "f1" in quality[c]]
    if not rows:
        return False
    ref_f1 = quality.get(reference_id, {}).get("f1")
    bar = None if ref_f1 is None else ref_f1 - PASS_MARGIN_PP
    _write_csv(
        out / "quality_f1.csv", ["config_id", "f1", "f1_ci_low", "f1_ci_high", "comparison", "pass_bar_f1"],
        [{"config_id": c, "f1": q["f1"], "f1_ci_low": q["f1_ci_low"], "f1_ci_high": q["f1_ci_high"],
          "comparison": q.get("comparison", NA), "pass_bar_f1": bar} for c, q in rows],
    )

    cross = any(q.get("comparison") == CROSS_ENGINE for _, q in rows)
    legend_lines = (2 if cross else 0) + (1 if bar is not None else 0)
    legend_h = 0.22 * legend_lines
    height = 1.8 + legend_h + 0.5 * len(rows)  # inches: title above, x axis + legend + footer below
    fig = Figure(figsize=(7, height), facecolor=SURFACE)
    bottom, top = (0.95 + legend_h) / height, 1 - 0.55 / height
    ax = fig.add_axes((0.24, bottom, 0.72, top - bottom))
    _style_axes(ax, "Answer quality: F1 with 95% CI")
    for i, (config_id, q) in enumerate(rows):
        slot = slots[config_id]
        hollow = q.get("comparison") == CROSS_ENGINE  # cross-engine: hollow marker and dashed whisker
        container = ax.errorbar(
            [q["f1"]], [i], xerr=[[q["f1"] - q["f1_ci_low"]], [q["f1_ci_high"] - q["f1"]]], fmt=MARKERS[slot],
            color=PALETTE[slot], markersize=8, markeredgecolor=PALETTE[slot] if hollow else SURFACE,
            markerfacecolor=SURFACE if hollow else PALETTE[slot], markeredgewidth=1.8 if hollow else 1.5,
            elinewidth=2, capsize=3,
        )
        if hollow:
            for bars in container.lines[2]:
                bars.set_linestyle((0, (4, 2)))
        ax.text(q["f1_ci_high"] + 0.4, i, f"{q['f1']:.1f}", va="center", ha="left", fontsize=8.5, color=TEXT)
    handles: list = []
    if cross:
        handles += [
            Line2D([], [], color=TEXT_MUTED, marker="o", markersize=7, linewidth=2,
                   label="filled: quantization (same engine as the reference)"),
            Line2D([], [], color=TEXT_MUTED, marker="o", markersize=7, linewidth=2, linestyle=(0, (4, 2)),
                   markerfacecolor=SURFACE, label="hollow, dashed: engine/provider effect (different engine)"),
        ]
    if bar is not None:
        handles.append(ax.axvline(bar, color=TEXT_MUTED, linestyle="--", linewidth=1.2,
                                  label=f"pass bar: {reference_id} F1 - 2.0 (quantization rows only)"))
    if handles:
        ax.legend(handles=handles, frameon=False, fontsize=8.5, labelcolor=TEXT, loc="upper left",
                  bbox_to_anchor=(0, -0.62 / (top - bottom) / height))
    ax.set_yticks(range(len(rows)), [c for c, _ in rows])
    ax.set_ylim(len(rows) - 0.5, -0.5)
    low = min(q["f1_ci_low"] for _, q in rows if q["f1_ci_low"] is not None)
    high = max(q["f1_ci_high"] for _, q in rows)
    left = min(low, bar) if bar is not None else low
    ax.set_xlim(left - 2, high + 4)
    ax.set_xlabel("F1 (percentage points)")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    _save(fig, out / "quality_f1.png", "Dots: mean F1 over the quality item list; whiskers: 95% bootstrap CI. "
          "Cross-engine rows are not quantization loss.")
    return True


def _remove_stale(out: Path, name: str) -> None:
    for suffix in (".png", ".csv"):
        (out / f"{name}{suffix}").unlink(missing_ok=True)


def build_report(
    results_root: Path = Path("results"),
    out: Path = Path("reports"),
    reference_id: str = "local-llamacpp-bf16",
) -> None:
    """Write ``results.md``, ``summary.csv`` and the chart PNGs (each with a CSV of its values) into ``out``.

    Raises ValueError when there is no complete run, or when a config's quality items cannot be paired with
    the reference's (neither item set contains the other).
    """
    results_root, out = Path(results_root), Path(out)
    runs = load_latest_runs(results_root)
    if not runs:
        raise ValueError(f"no complete run (directory with summary.json) found under {results_root}")
    out.mkdir(parents=True, exist_ok=True)

    slots = _slots(list(runs))
    runs = dict(sorted(runs.items(), key=lambda kv: slots[kv[0]]))  # table and CSV rows in colour-slot order
    ref = runs.get(reference_id)
    quality = {config_id: _quality_block(run, ref, reference_id) for config_id, run in runs.items()}

    _write_csv(out / "summary.csv", CSV_COLUMNS, _csv_rows(runs, quality))
    (out / "results.md").write_text(_results_md(runs, quality, reference_id), encoding="utf-8", newline="\n")

    charts = {
        "ttft_p95_vs_concurrency": lambda: _line_chart(
            runs, slots, out, name="ttft_p95_vs_concurrency", key="ttft_p95", scale=1.0, unit="s",
            title="Time to first token, p95", ylabel="TTFT p95 (s)"),
        "tpot_p95_vs_concurrency": lambda: _line_chart(
            runs, slots, out, name="tpot_p95_vs_concurrency", key="tpot_p95", scale=1000.0, unit="ms",
            title="Time per output token, p95", ylabel="TPOT p95 (ms)"),
        "throughput_vs_concurrency": lambda: _line_chart(
            runs, slots, out, name="throughput_vs_concurrency", key="output_tok_per_s", scale=1.0, unit="tok/s",
            title="Output throughput", ylabel="Output tokens per second"),
        "quality_f1": lambda: _quality_chart(runs, quality, slots, out, reference_id),
    }
    for name, draw in charts.items():
        if not draw():
            _remove_stale(out, name)

"""Report tests run on synthetic run directories built in tmp_path; no real results are needed."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from bench.cli import main
from bench.report import build_report, load_latest_runs
from bench.scoring import bootstrap_ci, paired_bootstrap_diff, passes_bar

REF = "local-llamacpp-bf16"
LEVELS = (1, 8, 32)


def agg(median: float, spread: float = 0.1) -> dict:
    return {"median": median, "min": median * (1 - spread), "max": median * (1 + spread)}


def perf_summary(scale: float = 1.0, error_flag: bool = False, usage_missing: float = 0) -> dict:
    out = {}
    for level in LEVELS:
        aggregate = {
            "n": agg(32), "errors": agg(0), "error_rate": agg(0.0), "error_flag": error_flag,
            "usage_missing_count": agg(usage_missing), "reasoning_leak_count": agg(0),
        }
        for key, base in (
            ("ttft_p50", 0.2), ("ttft_p95", 0.4), ("tpot_p50", 0.03), ("tpot_p95", 0.04),
            ("itl_p50", 0.03), ("itl_p95", 0.05), ("e2e_p50", 5.0), ("e2e_p95", 6.0),
        ):
            aggregate[key] = agg(base * scale * (1 + level / 8))
        aggregate["output_tok_per_s"] = agg(30.0 / scale * level ** 0.5)
        aggregate["req_per_s"] = agg(0.5 * level ** 0.5)
        out[str(level)] = {"reps": [], "aggregate": aggregate}
    return out


def quality_summary(f1_by_item: dict[str, float]) -> dict:
    mean_f1, lo_f1, hi_f1 = bootstrap_ci(list(f1_by_item.values()))
    ems = [float(v == 1.0) for v in f1_by_item.values()]
    mean_em, lo_em, hi_em = bootstrap_ci(ems)
    return {
        "n": len(f1_by_item),
        "em": {"mean": mean_em, "ci_low": lo_em, "ci_high": hi_em},
        "f1": {"mean": mean_f1, "ci_low": lo_f1, "ci_high": hi_f1},
        "errors": 0,
        "usage_missing_count": 0,
        "per_item": {i: {"em": float(v == 1.0), "f1": v, "prediction": "x"} for i, v in f1_by_item.items()},
    }


def memory(
    baseline: float = 1000.0, peaks: tuple[float, ...] = (6000.0, 6100.0, 6500.0), source: str = "windows_gpu",
    *, prelaunch_failed: bool = False, failed_levels: tuple[int, ...] = (), old_shape: bool = False,
) -> dict:
    """Memory file as the runner writes it; a failed sampler reports zeros, samples 0 and errors >= 1."""

    def sampler(base: float, peak: float, failed: bool) -> dict:
        if failed:
            return {"baseline_mb": 0, "peak_mb": 0, "peak_delta_mb": 0, "peak_rss_mb": None, "samples": 0,
                    "errors": 1, "source": source, "last_error": "ImportError: no win32pdh"}
        return {"baseline_mb": base, "peak_mb": peak, "peak_delta_mb": peak - base, "peak_rss_mb": None,
                "samples": 40, "errors": 0, "source": source}

    pre = sampler(baseline, baseline, prelaunch_failed)
    return {
        "prelaunch": pre if old_shape else {"prelaunch_baseline_mb": pre["baseline_mb"], "sampler": pre},
        "levels": {
            str(level): sampler(baseline + 50, peak, level in failed_levels)
            for level, peak in zip(LEVELS, peaks)
        },
    }


def make_run(
    root: Path, config_id: str, stamp: str = "20261210-100000", *, complete: bool = True,
    f1: dict[str, float] | None = None, perf: dict | None = None, mem: dict | None = None,
    engine_version: str = "version: 12924 (abc)\nbuilt with clang", natural_length: bool = False, limit=None,
    engine: str = "llamacpp",
) -> Path:
    run_dir = root / f"{config_id}__{stamp}"
    run_dir.mkdir(parents=True)
    perf_extra = {} if natural_length else {"ignore_eos": True}
    (run_dir / "meta.json").write_text(json.dumps({
        "config": {"id": config_id, "engine": engine, "perf_extra_body": perf_extra},
        "engine_version": engine_version, "model_sha256": "ab" * 32, "harness_git_sha": "0123456789abcdef",
        "harness_dirty": False,
    }), encoding="utf-8")
    if f1 is not None:
        (run_dir / "quality_summary.json").write_text(json.dumps(quality_summary(f1)), encoding="utf-8")
    if perf is not None:
        (run_dir / "perf_summary.json").write_text(json.dumps(perf), encoding="utf-8")
    if mem is not None:
        (run_dir / "memory.json").write_text(json.dumps(mem), encoding="utf-8")
    if complete:
        phases = [p for p, data in (("perf", perf), ("quality", f1)) if data is not None]
        (run_dir / "summary.json").write_text(json.dumps({
            "run_id": run_dir.name, "config_id": config_id, "phases": phases, "limit": limit,
            "started_utc": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}T10:00:00Z",
        }), encoding="utf-8")
    return run_dir


def items(n: int, prefix: str = "r", good: int | None = None) -> dict[str, float]:
    """n items: the first `good` score 1.0, the rest 0.0 (default: 2/3 good)."""
    good = (2 * n) // 3 if good is None else good
    return {f"{prefix}{i}": (1.0 if i < good else 0.0) for i in range(n)}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def results(tmp_path) -> Path:
    root = tmp_path / "results"
    root.mkdir()
    return root


def test_report_ignores_incomplete_runs(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=memory())
    make_run(results, "local-llamacpp-q8", complete=False, f1=items(30), perf=perf_summary(2.0))
    out = tmp_path / "reports"
    build_report(results, out, REF)

    assert set(load_latest_runs(results)) == {REF}
    assert {r["config_id"] for r in read_csv(out / "summary.csv")} == {REF}
    assert "local-llamacpp-q8" not in (out / "results.md").read_text(encoding="utf-8")


def test_report_picks_latest_complete_run_per_config(results, tmp_path):
    # newest directory created first, so creation order cannot make the test pass by accident
    make_run(results, REF, "20261204-090000", complete=False, f1=items(30, good=30), perf=perf_summary())
    make_run(results, REF, "20261203-090000", f1=items(30, good=20), perf=perf_summary())
    make_run(results, REF, "20261201-090000", f1=items(30, good=10), perf=perf_summary())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    rows = read_csv(out / "summary.csv")
    assert {r["run_id"] for r in rows} == {f"{REF}__20261203-090000"}
    assert float(rows[0]["f1"]) == pytest.approx(100 * 20 / 30)


def test_summary_csv_has_one_row_per_config_and_level(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=memory())
    make_run(results, "local-llamacpp-q4", f1=items(30, good=19), perf=perf_summary(0.5), mem=memory())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    rows = read_csv(out / "summary.csv")
    assert len(rows) == 6
    assert sorted((r["config_id"], int(r["concurrency"])) for r in rows) == sorted(
        (c, lv) for c in (REF, "local-llamacpp-q4") for lv in LEVELS
    )
    first = next(r for r in rows if r["config_id"] == REF and r["concurrency"] == "8")
    assert float(first["ttft_p95_s_median"]) == pytest.approx(0.4 * 2.0)
    assert float(first["ttft_p95_s_min"]) < float(first["ttft_p95_s_median"]) < float(first["ttft_p95_s_max"])
    assert float(first["output_tok_per_s_median"]) == pytest.approx(30.0 * 8 ** 0.5)
    assert first["error_flag"] == "False"
    # memory footprint = level peak - prelaunch baseline (not the level's own baseline)
    assert float(first["gpu_mem_peak_delta_mb"]) == pytest.approx(6100.0 - 1000.0)


def test_quality_diff_uses_paired_items_vs_reference(results, tmp_path):
    ref_f1 = items(30)
    ref_f1.update({"extra_only_in_ref": 1.0})
    other_f1 = {k: (0.0 if k in ("r0", "r1", "r2", "r3", "r4") else v) for k, v in items(30).items()}
    make_run(results, REF, f1=ref_f1, perf=perf_summary())
    make_run(results, "local-llamacpp-q4", f1=other_f1, perf=perf_summary())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    common = sorted(other_f1)
    mean, low, high = paired_bootstrap_diff([other_f1[i] for i in common], [ref_f1[i] for i in common])
    rows = {r["config_id"]: r for r in read_csv(out / "summary.csv") if r["concurrency"] == "1"}
    q4 = rows["local-llamacpp-q4"]
    assert int(q4["n_paired"]) == 30
    assert float(q4["f1_diff_vs_ref"]) == pytest.approx(mean * 100)
    assert float(q4["f1_diff_ci_low"]) == pytest.approx(low * 100)
    assert float(q4["f1_diff_ci_high"]) == pytest.approx(high * 100)
    assert q4["passes_bar"] == ("yes" if passes_bar(mean * 100, low * 100) else "no") == "no"
    assert rows[REF]["passes_bar"] == "ref"
    assert rows[REF]["f1_diff_vs_ref"] == ""
    md = (out / "results.md").read_text(encoding="utf-8")
    assert "| ref |" in md and "| no |" in md


def test_quality_pass_when_within_bar(results, tmp_path):
    make_run(results, REF, f1=items(60), perf=perf_summary())
    make_run(results, "local-llamacpp-q8", f1=items(60), perf=perf_summary())
    build_report(results, tmp_path / "reports", REF)
    row = next(r for r in read_csv(tmp_path / "reports" / "summary.csv") if r["config_id"] == "local-llamacpp-q8")
    assert float(row["f1_diff_vs_ref"]) == 0.0 and row["passes_bar"] == "yes"


def test_mismatched_item_ids_raise_clear_error(results, tmp_path):
    make_run(results, REF, f1=items(20, prefix="r"))
    make_run(results, "local-llamacpp-q4", f1={**items(10, prefix="r"), **items(10, prefix="z")})
    with pytest.raises(ValueError, match=r"local-llamacpp-q4.*local-llamacpp-bf16.*10 item IDs in common"):
        build_report(results, tmp_path / "reports", REF)


def test_missing_reference_gives_na_not_crash(results, tmp_path):
    make_run(results, "local-llamacpp-q4", f1=items(30), perf=perf_summary(), mem=memory())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    row = read_csv(out / "summary.csv")[0]
    assert row["passes_bar"] == "n/a" and row["f1_diff_vs_ref"] == ""
    md = (out / "results.md").read_text(encoding="utf-8")
    assert f"Reference config `{REF}` has no complete run" in md


def test_results_md_table_and_footnotes(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=memory())
    make_run(results, "local-ollama-q4", f1=items(30), perf=perf_summary(1.5, error_flag=True, usage_missing=3),
             mem=memory(source="none"), natural_length=True, limit=5, engine="ollama")
    out = tmp_path / "reports"
    build_report(results, out, REF)
    md = (out / "results.md").read_text(encoding="utf-8")

    assert f"Δ F1 vs {REF} [95% CI]" in md
    assert "Peak GPU mem. delta (adapter-wide, MB)" in md
    ref_row = next(ln for ln in md.splitlines() if ln.startswith(f"| {REF} |"))
    cells = [c.strip() for c in ref_row.strip("|").split("|")]
    assert cells[2] == "ref" and cells[3] == "reference" and cells[4] == "ref"
    assert cells[5] == "0.45"  # ttft p95 @1 = 0.4 * 1.125 s, two decimals
    assert cells[6] == "45.0"  # tpot p95 @1 = 0.04 * 1.125 s = 45.0 ms
    assert cells[-1] == "5500"  # max over levels: 6500 - 1000
    ollama_row = next(ln for ln in md.splitlines() if ln.startswith("| local-ollama-q4 |"))
    assert ollama_row.rstrip().endswith("| n/a |")  # sampler `none` means no memory number
    assert "## Run metadata" in md and "abababababab" in md and "version: 12924 (abc)" in md
    assert "built with clang" not in md  # only the first line of the version output
    notes = md.split("## Notes")[1]
    assert "Natural output length" in notes and "local-ollama-q4" in notes
    assert "`usage_missing`" in notes and "Errors:" in notes and "Smoke run" in notes
    assert md == (out / "results.md").read_text(encoding="utf-8")


def test_quality_only_and_perf_only_runs(results, tmp_path):
    make_run(results, REF, f1=items(30))
    make_run(results, "local-llamacpp-q4", perf=perf_summary(), mem=memory())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    rows = {r["config_id"]: r for r in read_csv(out / "summary.csv") if r["config_id"] == REF or r["concurrency"] == "1"}
    assert rows[REF]["concurrency"] == "" and rows[REF]["f1"] != ""
    assert rows["local-llamacpp-q4"]["f1"] == "" and rows["local-llamacpp-q4"]["ttft_p95_s_median"] != ""
    assert (out / "quality_f1.png").exists() and (out / "ttft_p95_vs_concurrency.png").exists()


def test_charts_written_with_csv_siblings(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=memory())
    make_run(results, "local-llamacpp-q8", f1=items(30, good=19), perf=perf_summary(0.7), mem=memory())
    make_run(results, "local-llamacpp-q4", f1=items(30, good=18), perf=perf_summary(0.5), mem=memory())
    out = tmp_path / "reports"
    build_report(results, out, REF)

    for name in ("ttft_p95_vs_concurrency", "tpot_p95_vs_concurrency", "throughput_vs_concurrency", "quality_f1"):
        png, sibling = out / f"{name}.png", out / f"{name}.csv"
        assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and png.stat().st_size > 5000, name
        assert sibling.exists(), name

    tpot = read_csv(out / "tpot_p95_vs_concurrency.csv")
    assert len(tpot) == 9 and {r["unit"] for r in tpot} == {"ms"}
    ref1 = next(r for r in tpot if r["config_id"] == REF and r["concurrency"] == "1")
    assert float(ref1["median"]) == pytest.approx(45.0)  # plotted in ms
    assert float(ref1["min"]) < 45.0 < float(ref1["max"])
    thr = read_csv(out / "throughput_vs_concurrency.csv")
    assert {r["unit"] for r in thr} == {"tok/s"}

    quality = read_csv(out / "quality_f1.csv")
    ref_q = next(r for r in quality if r["config_id"] == REF)
    assert float(ref_q["pass_bar_f1"]) == pytest.approx(float(ref_q["f1"]) - 2.0)
    assert len(quality) == 3


def test_charts_work_without_reference_and_stale_charts_are_removed(results, tmp_path):
    out = tmp_path / "reports"
    out.mkdir()
    (out / "quality_f1.png").write_bytes(b"stale")
    (out / "quality_f1.csv").write_text("stale", encoding="utf-8")
    make_run(results, "local-llamacpp-q4", perf=perf_summary())
    build_report(results, out, REF)

    assert not (out / "quality_f1.png").exists() and not (out / "quality_f1.csv").exists()
    assert (out / "throughput_vs_concurrency.png").exists()

    make_run(results, "local-llamacpp-q8", "20261211-100000", f1=items(30))
    build_report(results, out, REF)
    assert next(iter(read_csv(out / "quality_f1.csv")))["pass_bar_f1"] == ""


def test_unknown_configs_get_stable_distinct_colours(results, tmp_path):
    from bench.report import PALETTE, _slots

    alone = _slots(["local-llamacpp-q4"])["local-llamacpp-q4"]
    assert alone == _slots(["local-llamacpp-q4", REF, "gemini-flash-lite"])["local-llamacpp-q4"]  # nobody repainted
    slots = _slots(["gemini-flash-lite", "local-llamacpp-q4", "vllm-a"])
    assert slots["local-llamacpp-q4"] == 2 and len({*slots.values()}) == 3
    assert slots["gemini-flash-lite"] < slots["vllm-a"]
    with pytest.raises(ValueError, match="at most"):
        _slots([f"cfg{i}" for i in range(len(PALETTE) + 1)])


def test_no_complete_runs_is_a_clear_error(results, tmp_path):
    make_run(results, REF, complete=False, f1=items(10))
    with pytest.raises(ValueError, match="no complete run"):
        build_report(results, tmp_path / "reports", REF)


def test_cli_report_subcommand(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=memory())
    out = tmp_path / "reports"
    assert main(["report", "--results", str(results), "--out", str(out)]) == 0
    assert (out / "results.md").exists() and (out / "summary.csv").exists()


def cells_of(md: str, config_id: str) -> list[str]:
    line = next(ln for ln in md.splitlines() if ln.startswith(f"| {config_id} |"))
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_cross_engine_row_is_labelled_and_gets_no_verdict(results, tmp_path):
    ref_f1 = items(60)
    worse = {k: (0.0 if k in ("r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7") else v) for k, v in ref_f1.items()}
    make_run(results, REF, f1=ref_f1, perf=perf_summary())
    make_run(results, "local-llamacpp-q4", f1=worse, perf=perf_summary())
    make_run(results, "local-ollama-q4", f1=worse, perf=perf_summary(), engine="ollama")
    out = tmp_path / "reports"
    build_report(results, out, REF)

    rows = {r["config_id"]: r for r in read_csv(out / "summary.csv") if r["concurrency"] == "1"}
    assert rows["local-llamacpp-q4"]["comparison"] == "quantization"
    assert rows["local-llamacpp-q4"]["passes_bar"] == "no"
    ollama = rows["local-ollama-q4"]
    assert ollama["comparison"] == "engine/provider effect"
    assert ollama["passes_bar"] == "n/a (cross-engine)"
    assert float(ollama["f1_diff_vs_ref"]) == pytest.approx(float(rows["local-llamacpp-q4"]["f1_diff_vs_ref"]))
    assert ollama["f1_diff_ci_low"] != ""  # the difference and its CI are still reported

    md = (out / "results.md").read_text(encoding="utf-8")
    assert cells_of(md, "local-ollama-q4")[3:5] == ["engine/provider effect", "n/a (cross-engine)"]
    assert cells_of(md, "local-llamacpp-q4")[3:5] == ["quantization", "no"]
    notes = md.split("## Notes")[1]
    assert "`engine/provider effect`" in notes and "not quantization loss" in notes and "local-ollama-q4" in notes

    chart = {r["config_id"]: r for r in read_csv(out / "quality_f1.csv")}
    assert chart["local-ollama-q4"]["comparison"] == "engine/provider effect"
    assert chart["local-llamacpp-q4"]["comparison"] == "quantization"
    assert chart[REF]["comparison"] == "reference"
    assert (out / "quality_f1.png").stat().st_size > 5000


def test_no_cross_engine_note_when_all_same_engine(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary())
    make_run(results, "local-llamacpp-q8", f1=items(30), perf=perf_summary())
    build_report(results, tmp_path / "reports", REF)
    notes = (tmp_path / "reports" / "results.md").read_text(encoding="utf-8").split("## Notes")
    assert len(notes) == 1 or "engine/provider effect" not in notes[1]


def test_unknown_engine_is_not_treated_as_same_engine(results, tmp_path):
    make_run(results, REF, f1=items(30), perf=perf_summary())
    run_dir = make_run(results, "local-llamacpp-q8", f1=items(30), perf=perf_summary())
    (run_dir / "meta.json").write_text("{}", encoding="utf-8")
    build_report(results, tmp_path / "reports", REF)
    row = next(r for r in read_csv(tmp_path / "reports" / "summary.csv") if r["config_id"] == "local-llamacpp-q8")
    assert row["comparison"] == "engine/provider effect" and row["passes_bar"] == "n/a (cross-engine)"


def footprints_of(results, tmp_path, mem) -> list[str]:
    make_run(results, REF, f1=items(30), perf=perf_summary(), mem=mem)
    out = tmp_path / "reports"
    build_report(results, out, REF)
    rows = sorted(read_csv(out / "summary.csv"), key=lambda r: int(r["concurrency"]))
    return [r["gpu_mem_peak_delta_mb"] for r in rows]


def test_failed_level_sampler_gives_na_for_that_level(results, tmp_path):
    values = footprints_of(results, tmp_path, memory(failed_levels=(8,)))
    assert [float(values[0]), values[1], float(values[2])] == [5000.0, "", 5500.0]
    md = (tmp_path / "reports" / "results.md").read_text(encoding="utf-8")
    assert cells_of(md, REF)[-1] == "5500"  # max over the levels that were measured


def test_all_levels_failed_gives_na_in_table(results, tmp_path):
    assert footprints_of(results, tmp_path, memory(failed_levels=LEVELS)) == ["", "", ""]
    md = (tmp_path / "reports" / "results.md").read_text(encoding="utf-8")
    assert cells_of(md, REF)[-1] == "n/a"


@pytest.mark.parametrize("old_shape", [False, True])
def test_failed_prelaunch_sampler_gives_na_everywhere(results, tmp_path, old_shape):
    # without a trustworthy baseline a level's peak would read as the whole footprint
    assert footprints_of(results, tmp_path, memory(prelaunch_failed=True, old_shape=old_shape)) == ["", "", ""]
    md = (tmp_path / "reports" / "results.md").read_text(encoding="utf-8")
    assert cells_of(md, REF)[-1] == "n/a"


def test_prelaunch_old_shape_still_works(results, tmp_path):
    values = footprints_of(results, tmp_path, memory(old_shape=True))
    assert [float(v) for v in values] == [5000.0, 5100.0, 5500.0]


def test_sampler_with_errors_is_unusable_even_with_samples():
    from bench.report import _sampler_usable

    assert _sampler_usable({"samples": 10, "errors": 0, "source": "windows_gpu"})
    assert not _sampler_usable({"samples": 10, "errors": 2, "source": "windows_gpu"})
    assert not _sampler_usable({"samples": 0, "errors": 0, "source": "windows_gpu"})
    assert not _sampler_usable({"samples": 5, "errors": 0, "source": "none"})

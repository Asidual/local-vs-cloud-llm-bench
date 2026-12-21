"""M1 T1: repeats in run files, grouping and aggregation in the report."""

import copy
import re
from datetime import datetime, timezone
from pathlib import Path

from llmbench.config import Target
from llmbench.prompts import default_prompts
from llmbench.report import aggregate, group_runs, render
from llmbench.runner import BenchParams, build_run_file

TARGET = Target(name="t", base_url="http://x/v1", model="m", server_cmd="srv --a")
RANGE = re.compile(r"\d \(\d[\d.,]*–\d")


def dist(p50, p95=None):
    return {"p50": p50, "p95": p95 if p95 is not None else p50, "mean": p50, "n": 10}


def level(c, *, ttft95, tpot50, total, per_user, errors=0):
    return {"summary": {
        "concurrency": c, "requests": 16, "errors": errors, "error_samples": [], "wall_s": 10.0,
        "output_tokens": 1000, "tokens_from_usage": True,
        "ttft_ms": dist(ttft95 / 2, ttft95), "tpot_ms": dist(tpot50), "itl_ms": dist(tpot50),
        "e2e_ms": dist(5000), "output_tok_per_s": total, "per_user_tok_per_s_p50": per_user,
        "requests_per_s": 1.0, "gpu_mem_baseline_mib": 100, "gpu_mem_peak_mib": 9000,
    }, "requests": []}


def run(repeat, repeats, levels, *, sha="abc", name="t", cpu="cpu", server_cmd="srv --a"):
    return {
        "run_id": f"20261221T000000Z_{name}_r{repeat}", "git": {"commit": "c", "dirty": False},
        "host": {"cpu": cpu, "ram_gib": 32, "gpus": [{"name": "gpu"}]},
        "target": {"name": name, "runtime": "llama.cpp", "quant": "Q4_K_M", "server_cmd": server_cmd},
        "params": {"concurrency": [lv["summary"]["concurrency"] for lv in levels],
                   "max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": sha,
                   "repeat": repeat, "repeats": repeats},
        "levels": levels,
    }


def test_params_repeat_fields_and_run_id(tmp_path: Path):
    params = BenchParams(concurrency=[1], repeats=3, arrival="ramp", ramp_s=5.0)
    started = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)
    rf = build_run_file(TARGET, default_prompts(), params, {"levels": []}, started, tmp_path, repeat=2)
    assert rf["params"]["repeat"] == 2 and rf["params"]["repeats"] == 3
    assert rf["run_id"] == "20261221T100000Z_t_r2"


def test_single_run_keeps_its_old_run_id(tmp_path: Path):
    started = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)
    params = BenchParams(concurrency=[1], arrival="ramp", ramp_s=5.0)
    rf = build_run_file(TARGET, default_prompts(), params, {"levels": []}, started, tmp_path)
    assert rf["run_id"] == "20261221T100000Z_t"
    assert rf["params"]["repeat"] == 1 and rf["params"]["repeats"] == 1


def test_repeats_of_one_setup_form_one_group():
    a = run(1, 3, [level(1, ttft95=200, tpot50=17, total=56, per_user=58)])
    b = run(2, 3, [level(1, ttft95=260, tpot50=18, total=54, per_user=55)])
    c = run(3, 3, [level(1, ttft95=220, tpot50=19, total=50, per_user=53)])
    groups = group_runs([a, b, c])
    assert len(groups) == 1 and len(groups[0]) == 3


def test_different_prompts_hosts_or_server_commands_are_never_grouped():
    base = [level(1, ttft95=200, tpot50=17, total=56, per_user=58)]
    runs = [run(1, 1, base), run(1, 1, base, sha="other"), run(1, 1, base, cpu="other"),
            run(1, 1, base, server_cmd="srv --b"), run(1, 1, base, name="u")]
    assert len(group_runs(runs)) == 5


def test_runs_without_repeat_fields_still_group():
    a = run(1, 1, [level(1, ttft95=200, tpot50=17, total=56, per_user=58)])
    del a["params"]["repeat"], a["params"]["repeats"]
    b = copy.deepcopy(a)
    assert len(group_runs([a, b])) == 1


def test_aggregate_gives_median_and_range_per_level():
    a = run(1, 3, [level(1, ttft95=200, tpot50=17, total=56, per_user=58),
                   level(8, ttft95=250, tpot50=39, total=155, per_user=25)])
    b = run(2, 3, [level(1, ttft95=260, tpot50=18, total=54, per_user=55),
                   level(8, ttft95=300, tpot50=40, total=150, per_user=24, errors=1)])
    c = run(3, 3, [level(1, ttft95=220, tpot50=19, total=50, per_user=53),
                   level(8, ttft95=280, tpot50=41, total=160, per_user=26)])
    [g] = aggregate([a, b, c])
    l1, l8 = g["levels"]
    assert l1["concurrency"] == 1 and l1["n"] == 3
    assert l1["ttft_p95_ms"] == {"median": 220, "min": 200, "max": 260}
    assert l1["output_tok_per_s"] == {"median": 54, "min": 50, "max": 56}
    assert l8["errors"] == 1 and l8["requests"] == 48


def test_aggregate_handles_levels_missing_in_some_repeats():
    a = run(1, 2, [level(1, ttft95=200, tpot50=17, total=56, per_user=58),
                   level(8, ttft95=250, tpot50=39, total=155, per_user=25)])
    b = run(2, 2, [level(1, ttft95=260, tpot50=18, total=54, per_user=55)])  # aborted before 8
    [g] = aggregate([a, b])
    assert [lv["n"] for lv in g["levels"]] == [2, 1]


def test_render_shows_range_only_when_repeated():
    one = render([run(1, 1, [level(1, ttft95=200, tpot50=17, total=56, per_user=58)])])
    assert not RANGE.search(one)
    three = render([run(i, 3, [level(1, ttft95=200 + 10 * i, tpot50=17, total=56, per_user=58)])
                    for i in (1, 2, 3)])
    assert "220 (210–230)" in three
    assert "| 3 |" in three  # runs column

"""How users arrive in a level: spread over a ramp (main runs) or all at once (burst)."""

import asyncio
import time
from datetime import datetime, timezone

import httpx
import pytest

import llmbench.cli as cli
from llmbench.capacity import Slo, render_capacity
from llmbench.prompts import default_prompts
from llmbench.report import group_runs, render, setup_label
from llmbench.runner import BenchParams, build_run_file, run_level
from test_llmbench import TARGET, USAGE, sse, token


def test_start_delays():
    assert BenchParams([4], arrival="ramp", ramp_s=2.0).start_delays(4) == [0.0, 0.5, 1.0, 1.5]
    assert BenchParams([4], arrival="burst", ramp_s=2.0).start_delays(4) == [0.0] * 4
    assert BenchParams([1], arrival="ramp", ramp_s=2.0).start_delays(1) == [0.0]


def test_unknown_arrival_is_rejected():
    with pytest.raises(ValueError, match="arrival"):
        BenchParams([1], arrival="poisson")


def test_ramp_staggers_the_first_requests():
    starts = []

    async def handler(request):
        starts.append(time.perf_counter())
        await asyncio.sleep(0.5)  # busy past the ramp, so each request comes from its own user
        return httpx.Response(200, content=sse([token("a"), token("b"), USAGE]))

    params = BenchParams([3], arrival="ramp", ramp_s=0.3)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await run_level(c, TARGET, default_prompts(), 3, 3, params)

    results, _ = asyncio.run(go())
    assert all(r.ok for r in results)
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert all(0.07 < g < 0.2 for g in gaps), gaps


def test_run_file_records_the_arrival(tmp_path):
    started = datetime(2026, 12, 21, tzinfo=timezone.utc)
    rf = build_run_file(TARGET, default_prompts(), BenchParams([1], arrival="ramp", ramp_s=5.0),
                        {"levels": []}, started, tmp_path)
    assert rf["params"]["arrival"] == "ramp" and rf["params"]["ramp_s"] == 5.0
    burst = build_run_file(TARGET, default_prompts(), BenchParams([1], arrival="burst"),
                           {"levels": []}, started, tmp_path)
    assert burst["run_id"].endswith("_burst")


def summary(c):
    return {"concurrency": c, "requests": 16, "errors": 0, "error_samples": [], "wall_s": 1.0,
            "output_tokens": 100, "tokens_from_usage": True,
            **{k: {"p50": 10, "p95": 20, "mean": 10, "n": 1} for k in ("ttft_ms", "tpot_ms", "itl_ms", "e2e_ms")},
            "output_tok_per_s": 1.0, "per_user_tok_per_s_p50": 1.0, "requests_per_s": 1.0}


def run(arrival):
    params = {"max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": "abc"}
    if arrival:
        params["arrival"] = arrival
    return {"run_id": f"r_{arrival}", "git": {"commit": "c", "dirty": False},
            "host": {"cpu": "cpu", "gpus": [{"name": "gpu"}]},
            "target": {"name": "t", "runtime": "llama.cpp", "quant": "Q4_K_M", "server_cmd": "x"},
            "params": params, "levels": [{"summary": summary(1), "requests": []}]}


def test_ramp_and_burst_are_separate_setups_and_burst_is_labelled():
    runs = [run("ramp"), run("burst")]
    assert len(group_runs(runs)) == 2
    assert [setup_label(r) for r in runs] == ["t", "t (burst)"]
    assert "| t (burst) |" in render(runs)
    assert "**t (burst)**" in render_capacity(runs, Slo())


def test_old_run_files_without_arrival_keep_their_name():
    assert setup_label(run(None)) == "t"


def test_cli_defaults_to_a_five_second_ramp(monkeypatch):
    seen = {}

    def fake_run(args):
        seen["arrival"], seen["ramp_s"] = args.arrival, args.ramp_s
        return 0

    monkeypatch.setattr(cli, "cmd_run", fake_run)
    assert cli.main(["run"]) == 0
    assert seen == {"arrival": "ramp", "ramp_s": 5.0}

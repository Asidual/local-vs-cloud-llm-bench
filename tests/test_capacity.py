"""M1 T3: SLO file, pass / fail per level, capacity per setup."""

from pathlib import Path

import pytest

from llmbench.capacity import Slo, capacity, check_level, load_slo, render_capacity

REPO = Path(__file__).resolve().parents[1]
SLO = Slo(ttft_p95_ms=1000, tpot_p50_ms=100, max_errors=0)


def summ(c, ttft95=200, tpot50=40, errors=0):
    return {"concurrency": c, "requests": 16, "errors": errors,
            "ttft_ms": {"p50": ttft95 / 2, "p95": ttft95}, "tpot_ms": {"p50": tpot50, "p95": tpot50}}


def run(repeat, repeats, levels, name="t"):
    return {"run_id": f"{name}_r{repeat}", "git": {"commit": "c", "dirty": False},
            "host": {"cpu": "cpu", "gpus": [{"name": "gpu"}]},
            "target": {"name": name, "runtime": "llama.cpp", "quant": "Q4_K_M", "server_cmd": "x"},
            "params": {"max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": "abc",
                       "repeat": repeat, "repeats": repeats},
            "levels": [{"summary": s, "requests": []} for s in levels]}


def test_committed_slo_file_matches_the_spec():
    assert load_slo(REPO / "slo.toml") == SLO


def test_slo_file_rejects_unknown_keys(tmp_path):
    p = tmp_path / "slo.toml"
    p.write_text("ttft_p95_ms = 1000\ntpot_p50_ms = 100\nmax_errors = 0\nttft_p99_ms = 5\n")
    with pytest.raises(ValueError, match="ttft_p99_ms"):
        load_slo(p)


@pytest.mark.parametrize("level, reason", [
    (summ(1, ttft95=1421), "TTFT p95"),
    (summ(1, tpot50=120), "TPOT p50"),
    (summ(1, errors=2), "errors"),
])
def test_each_condition_can_fail_a_level(level, reason):
    fails = check_level(level, SLO)
    assert len(fails) == 1 and reason in fails[0]


def test_boundaries_pass():
    assert check_level(summ(1, ttft95=1000, tpot50=100), SLO) == []


def test_capacity_is_the_largest_level_passing_in_every_repeat():
    a = run(1, 2, [summ(1), summ(8), summ(32, ttft95=1421)])
    b = run(2, 2, [summ(1), summ(8), summ(32, ttft95=900)])
    [setup] = capacity([a, b], SLO)
    assert setup["capacity"] == 8
    l32 = setup["levels"][2]
    assert not l32["passes"] and l32["worst_ttft_p95_ms"] == 1421


def test_one_failing_repeat_fails_the_level():
    a = run(1, 3, [summ(1), summ(8)])
    b = run(2, 3, [summ(1), summ(8, ttft95=1200)])
    c = run(3, 3, [summ(1), summ(8)])
    assert capacity([a, b, c], SLO)[0]["capacity"] == 1


def test_levels_above_a_failure_do_not_count_and_are_flagged():
    r = run(1, 1, [summ(1), summ(8), summ(12, ttft95=1500), summ(16)])
    [setup] = capacity([r], SLO)
    assert setup["capacity"] == 8
    l16 = setup["levels"][3]
    assert l16["passes"] and l16["above_failure"]


def test_failing_at_the_first_level_gives_zero():
    [setup] = capacity([run(1, 1, [summ(1, ttft95=1675), summ(8)])], SLO)
    assert setup["capacity"] == 0


def test_level_missing_from_a_repeat_does_not_pass():
    a = run(1, 2, [summ(1), summ(8)])
    b = run(2, 2, [summ(1)])  # stopped before 8
    [setup] = capacity([a, b], SLO)
    assert setup["capacity"] == 1
    assert any("1 of 2 runs" in f for f in setup["levels"][1]["fails"])


def test_render_states_slo_capacity_and_reasons():
    out = render_capacity([run(1, 1, [summ(1), summ(8, ttft95=1421)])], SLO)
    assert "TTFT p95 ≤ 1000 ms" in out
    assert "**t**: capacity 1" in out
    assert "TTFT p95 1,421 ms > 1,000" in out

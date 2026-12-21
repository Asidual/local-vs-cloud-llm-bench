"""M1 T2: GPU power, clocks and temperature; energy per token; throttling warning."""

from llmbench.gpu import GpuSampler, parse_sample
from llmbench.report import render, warnings
from llmbench.runner import energy_per_token


def series(rows):
    """A fake reader and clock replaying (t, sample) rows, one row per reading."""
    it = iter(rows)
    state = {"t": 0.0}

    def reader():
        t, sample = next(it)
        state["t"] = t
        return sample

    return reader, (lambda: state["t"])


def s(mem, power, clock, temp):
    return {"mem_mib": mem, "power_w": power, "sm_clock_mhz": clock, "temp_c": temp}


def test_parse_sample_reads_one_line_and_tolerates_na():
    assert parse_sample("9191, 61.25, 1650, 71") == s(9191, 61.25, 1650, 71)
    assert parse_sample("9191, [N/A], 1650, [N/A]") == s(9191, None, 1650, None)
    assert parse_sample("garbage") is None


def take(sampler, n):
    for _ in range(n):
        sampler.record()


def test_energy_is_the_integral_of_power_over_time():
    reader, clock = series([(0.0, s(100, 10, 1500, 50)), (1.0, s(9000, 20, 1500, 60)),
                            (2.0, s(9100, 30, 1500, 70))])
    g = GpuSampler(reader=reader, clock=clock)
    take(g, 3)
    r = g.result()
    assert r["gpu_energy_j"] == 40.0  # (10+20)/2 + (20+30)/2
    assert r["gpu_power_mean_w"] == 20.0 and r["gpu_power_peak_w"] == 30
    assert r["gpu_mem_baseline_mib"] == 100 and r["gpu_mem_peak_mib"] == 9100
    assert r["gpu_temp_peak_c"] == 70


def test_clock_stats_use_the_median_so_idle_edges_do_not_count():
    rows = [(0.0, s(1, 10, 210, 50))] + [(float(i), s(1, 60, 1800, 70)) for i in range(1, 9)] \
        + [(9.0, s(1, 10, 210, 50))]
    reader, clock = series(rows)
    g = GpuSampler(reader=reader, clock=clock)
    take(g, len(rows))
    r = g.result()
    assert r["gpu_sm_clock_max_mhz"] == 1800 and r["gpu_sm_clock_min_mhz"] == 210
    assert r["gpu_sm_clock_median_mhz"] == 1800


def test_no_gpu_records_nothing():
    g = GpuSampler(reader=lambda: None, clock=lambda: 0.0)
    take(g, 3)
    r = g.result()
    assert r["gpu_mem_peak_mib"] is None and r["gpu_energy_j"] is None
    assert r["gpu_sm_clock_median_mhz"] is None


def test_power_not_reported_gives_no_energy():
    reader, clock = series([(0.0, s(1, None, 1500, 50)), (1.0, s(1, None, 1500, 50))])
    g = GpuSampler(reader=reader, clock=clock)
    take(g, 2)
    assert g.result()["gpu_energy_j"] is None


def test_energy_per_token():
    assert energy_per_token({"gpu_energy_j": 300.0, "output_tokens": 1000}) == 0.3
    assert energy_per_token({"gpu_energy_j": None, "output_tokens": 1000}) is None
    assert energy_per_token({"gpu_energy_j": 300.0, "output_tokens": 0}) is None


def run_with(summary_extra):
    summary = {
        "concurrency": 8, "requests": 16, "errors": 0, "error_samples": [], "wall_s": 10.0,
        "output_tokens": 1000, "tokens_from_usage": True,
        **{k: {"p50": 1, "p95": 1, "mean": 1, "n": 1} for k in ("ttft_ms", "tpot_ms", "itl_ms", "e2e_ms")},
        "output_tok_per_s": 100.0, "per_user_tok_per_s_p50": 12.0, "requests_per_s": 1.0,
        "gpu_mem_baseline_mib": 1, "gpu_mem_peak_mib": 2, **summary_extra,
    }
    return {"run_id": "r", "git": {"commit": "c", "dirty": False},
            "host": {"cpu": "cpu", "gpus": [{"name": "gpu"}]},
            "target": {"name": "t", "runtime": "llama.cpp", "quant": "Q4_K_M", "server_cmd": "x"},
            "params": {"max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": "abc"},
            "levels": [{"summary": summary, "requests": []}]}


def test_throttling_warning_when_median_clock_drops_more_than_15_percent():
    hot = run_with({"gpu_sm_clock_max_mhz": 1800, "gpu_sm_clock_median_mhz": 1400})
    cool = run_with({"gpu_sm_clock_max_mhz": 1800, "gpu_sm_clock_median_mhz": 1700})
    assert any("throttl" in w for w in warnings([hot]))
    assert not any("throttl" in w for w in warnings([cool]))


def test_report_has_a_joules_per_token_column():
    out = render([run_with({"gpu_j_per_output_token": 0.3})])
    assert "J/token" in out and "0.30" in out
    old = render([run_with({})])  # run files from before T2
    assert "J/token" in old

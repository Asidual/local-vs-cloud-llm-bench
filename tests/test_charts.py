"""M1 T4: hand-built SVG charts from run files."""

import xml.etree.ElementTree as ET

from llmbench.capacity import Slo
from llmbench.charts import PLOT, build_charts, line_chart, y_px

NS = {"s": "http://www.w3.org/2000/svg"}
SLO = Slo(ttft_p95_ms=1000, tpot_p50_ms=100, max_errors=0)


def summ(c, ttft95, tpot50, total):
    return {"concurrency": c, "requests": 16, "errors": 0, "error_samples": [], "wall_s": 1.0,
            "output_tokens": 100, "tokens_from_usage": True,
            "ttft_ms": {"p50": ttft95 / 2, "p95": ttft95}, "tpot_ms": {"p50": tpot50, "p95": tpot50},
            "output_tok_per_s": total, "per_user_tok_per_s_p50": 1000 / tpot50,
            "gpu_mem_peak_mib": 1}


def run(name, repeat, levels):
    return {"run_id": f"{name}_{repeat}", "git": {"commit": "c", "dirty": False},
            "host": {"cpu": "cpu", "gpus": [{"name": "gpu"}]},
            "target": {"name": name, "runtime": "llama.cpp", "quant": "Q4_K_M", "server_cmd": "x"},
            "params": {"max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": "abc",
                       "repeat": repeat, "repeats": 2},
            "levels": [{"summary": s, "requests": []} for s in levels]}


RUNS = [
    run("a", 1, [summ(1, 200, 17, 56), summ(8, 260, 39, 155), summ(32, 1421, 70, 320)]),
    run("a", 2, [summ(1, 210, 18, 54), summ(8, 250, 40, 150), summ(32, 1300, 72, 310)]),
    run("b", 1, [summ(1, 1675, 17, 51), summ(8, 194, 36, 175)]),
]


def parse(svg):
    return ET.fromstring(svg)


def test_three_charts_are_well_formed_svg():
    charts = build_charts(RUNS, SLO)
    assert set(charts) == {"decode_per_user.svg", "ttft_p95.svg", "total_throughput.svg"}
    for svg in charts.values():
        assert parse(svg).tag.endswith("svg")


def test_one_series_per_target_and_a_band_only_when_repeated():
    root = parse(build_charts(RUNS, SLO)["ttft_p95.svg"])
    series = root.findall(".//s:polyline[@data-series]", NS)
    assert sorted(s.get("data-series") for s in series) == ["a", "b"]
    bands = root.findall(".//s:polygon[@data-band]", NS)
    assert [b.get("data-band") for b in bands] == ["a"]  # b has one run


def test_axis_covers_the_data_and_the_slo():
    root = parse(build_charts(RUNS, SLO)["ttft_p95.svg"])
    assert float(root.get("data-y-max")) >= 1675


def test_slo_line_sits_at_its_value():
    root = parse(build_charts(RUNS, SLO)["ttft_p95.svg"])
    y_max = float(root.get("data-y-max"))
    line = root.find(".//s:line[@data-slo]", NS)
    assert float(line.get("data-slo")) == 1000
    assert abs(float(line.get("y1")) - y_px(1000, y_max)) < 0.01


def test_decode_chart_converts_tpot_to_tokens_per_second():
    root = parse(build_charts(RUNS, SLO)["decode_per_user.svg"])
    line = root.find(".//s:line[@data-slo]", NS)
    assert float(line.get("data-slo")) == 10  # 1000 / 100 ms


def test_y_scale_maps_zero_to_the_baseline():
    assert y_px(0, 100) == PLOT["bottom"]
    assert y_px(100, 100) == PLOT["top"]


def test_text_is_escaped():
    svg = line_chart([{"name": "a<b", "points": [(1, 5, 5, 5)]}], title="x & y", y_label="t")
    parse(svg)  # would raise on a raw "<" or "&"

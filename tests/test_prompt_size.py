"""M1 T5: TTFT split by prompt size, to tell prefill from queueing."""

import json

from llmbench.cli import main
from llmbench.report import render_by_prompt_size, ttft_by_prompt_size


def req(prompt_id, ttft_s, prompt_tokens=100, error=None):
    return {"prompt_id": prompt_id, "t_start": 0.0, "t_first": None if error else ttft_s,
            "t_end": None if error else ttft_s + 1, "chunk_times": [], "output_tokens": 10,
            "prompt_tokens": prompt_tokens, "tokens_from_usage": True, "error": error}


def run(requests, c=1, name="t"):
    summary = {"concurrency": c, "requests": len(requests), "errors": 0, "error_samples": [],
               "tokens_from_usage": True}
    return {"run_id": "r", "git": {"commit": "c", "dirty": False},
            "host": {"cpu": "cpu", "gpus": [{"name": "gpu"}]},
            "target": {"name": name, "server_cmd": "x"},
            "params": {"max_tokens": 256, "temperature": 0.0, "prompt_set_sha256": "abc"},
            "levels": [{"summary": summary, "requests": requests}]}


RUN = run([req("short-01", 0.05, 20), req("short-02", 0.07, 22), req("long-01", 1.6, 900),
           req("long-02", 0.3, 950), req("medium-a", 0.1, 400), req("long-03", 0.2, error="boom")])


def test_groups_by_size_in_order_and_skips_failed_requests():
    rows = ttft_by_prompt_size([RUN])
    assert [r["size"] for r in rows] == ["short", "medium", "long"]
    long_ = rows[2]
    assert long_["n"] == 2 and long_["max_ms"] == 1600
    assert long_["prompt_tokens_mean"] == 925


def test_render_has_one_row_per_setup_level_and_size():
    out = render_by_prompt_size([RUN])
    assert out.count("\n| t | 1 |") == 3
    assert "1,600" in out


def test_report_flag_appends_the_split(tmp_path, capsys):
    p = tmp_path / "r.json"
    full = run([req("short-01", 0.05)])
    full["levels"][0]["summary"].update({
        "wall_s": 1.0, "output_tokens": 10,
        **{k: {"p50": 1, "p95": 1, "mean": 1, "n": 1} for k in ("ttft_ms", "tpot_ms", "itl_ms", "e2e_ms")},
        "output_tok_per_s": 1.0, "per_user_tok_per_s_p50": 1.0, "requests_per_s": 1.0})
    full["target"].update({"runtime": "llama.cpp", "quant": "Q4_K_M"})
    p.write_text(json.dumps(full), encoding="utf-8")
    assert main(["report", str(p), "--by-prompt-size"]) == 0
    assert "TTFT by prompt size" in capsys.readouterr().out

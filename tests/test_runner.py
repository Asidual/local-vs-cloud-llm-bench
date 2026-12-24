import json
import os
import socket
import sys
import time
from pathlib import Path

import httpx
import psutil
import pytest
import yaml

from bench import engine as engine_mod
from bench import runner
from bench.cli import main as cli_main
from bench.config import load_config
from bench.dataset import Item
from bench.client import RequestRecord
from bench.engine import Engine, EngineCrashedError, EngineStartError, normalize_argv
from bench.runner import ReasoningLeakError, RunAbortedError, run_config, score_quality

FAKE_SERVER = Path(__file__).parent / "fake_server.py"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_items(n: int, prefix: str) -> dict[str, Item]:
    return {
        f"{prefix}{i}": Item(
            id=f"{prefix}{i}",
            question=f"Is question {i} answerable?",
            answer="yes" if i % 2 == 0 else "Paris",
            titles=["A", "B"],
            paragraphs=[["First sentence. ", "Second."], ["Other text."]],
        )
        for i in range(n)
    }


@pytest.fixture
def eval_data(monkeypatch):
    quality = make_items(8, "q")
    perf = make_items(4, "p")
    items = {**quality, **perf}
    monkeypatch.setattr(runner, "load_eval_data", lambda: (items, list(quality), list(perf)))
    return items, list(quality), list(perf)


@pytest.fixture
def stub_meta(monkeypatch):
    monkeypatch.setattr(runner, "collect_meta", lambda cfg, extra: {"stub": True, "extra": extra})


def write_cfg(tmp_path: Path, server_args: list[str] = (), launch: bool = True, **overrides) -> tuple[Path, Path]:
    """Config launching the fake server on a free port; returns (config path, pid file)."""
    port = free_port()
    pid_file = tmp_path / "server.pid"
    data = {
        "id": "fake",
        "placement": "local",
        "engine": "fake",
        "base_url": f"http://127.0.0.1:{port}/v1",
        "model": "fake-model",
        "health_url": f"http://127.0.0.1:{port}/health",
        "concurrency": [1, 2],
        "repetitions": 1,
        "memory_sampler": "none",
    }
    if launch:
        data["launch"] = [
            sys.executable, str(FAKE_SERVER), "--port", str(port), "--pid-file", str(pid_file), *server_args
        ]
    data.update(overrides)
    path = tmp_path / "fake.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path, pid_file


def read_pids(pid_file: Path) -> list[int]:
    return [int(line) for line in pid_file.read_text(encoding="utf-8").split()]


def assert_all_gone(pids: list[int], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        alive = [p for p in pids if psutil.pid_exists(p)]
        if not alive:
            return
        time.sleep(0.1)
    raise AssertionError(f"processes still alive: {alive}")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_run_config_end_to_end_small(tmp_path, eval_data):
    _, quality_ids, perf_ids = eval_data
    cfg_path, pid_file = write_cfg(tmp_path, ["--tokens", "8", "--delay", "0.001"])

    run_dir = run_config(cfg_path, out_root=tmp_path / "results", limit=5)

    assert run_dir.parent == tmp_path / "results"
    assert run_dir.name.startswith("fake__")
    for name in ("meta.json", "engine.log", "quality.jsonl", "quality_summary.json", "perf.jsonl",
                 "perf_summary.json", "memory.json", "summary.json"):
        assert (run_dir / name).is_file(), name

    quality = json.loads((run_dir / "quality_summary.json").read_text(encoding="utf-8"))
    assert quality["n"] == 5
    assert set(quality["per_item"]) == set(quality_ids[:5])
    assert quality["errors"] == 0 and quality["reasoning_leak_count"] == 0
    for key in ("em", "f1"):
        assert set(quality[key]) == {"mean", "ci_low", "ci_high"}
        assert 0.0 <= quality[key]["ci_low"] <= quality[key]["mean"] <= quality[key]["ci_high"] <= 1.0
    # the fake server answers "yes tok tok ..." (8 tokens), which matches no gold answer exactly
    assert quality["em"]["mean"] == 0.0
    assert all(v["prediction"].startswith("yes") for v in quality["per_item"].values())
    quality_records = read_jsonl(run_dir / "quality.jsonl")
    assert [r["item_id"] for r in quality_records] == quality_ids[:5]
    assert all(r["phase"] == "quality" for r in quality_records)

    perf = json.loads((run_dir / "perf_summary.json").read_text(encoding="utf-8"))
    assert set(perf) == {"1", "2"}
    for level in perf.values():
        assert len(level["reps"]) == 1
        assert level["reps"][0]["n"] == 5  # window truncated by limit
        assert level["aggregate"]["ttft_p95"]["median"] is not None
    records = read_jsonl(run_dir / "perf.jsonl")
    assert len(records) == 2 * (4 + 5)  # per level: warm-up max(4, N) = 4 plus 5 measured
    assert len({r["request_uid"] for r in records}) == len(records)
    assert {r["item_id"] for r in records} == set(perf_ids)
    assert all(r["completion_tokens"] == 8 and r["error"] is None for r in records)

    memory = json.loads((run_dir / "memory.json").read_text(encoding="utf-8"))
    assert set(memory) == {"prelaunch", "levels"}
    assert set(memory["levels"]) == {"1", "2"}
    assert "prelaunch_baseline_mb" in memory["prelaunch"]

    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["extra"]["limit"] == 5
    assert meta["extra"]["run_id"] == run_dir.name
    assert meta["extra"]["phases"] == ["perf", "quality"]
    assert meta["engine_version"] is None  # real collect_meta ran

    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["run_id"] == run_dir.name
    assert summary["config_id"] == "fake"
    assert summary["headline"]["quality_f1_mean"] == quality["f1"]["mean"]
    assert summary["headline"]["quality_errors"] == 0
    assert set(summary["headline"]["perf"]) == {"1", "2"}
    assert summary["headline"]["perf"]["1"] == {
        "ttft_p95": perf["1"]["aggregate"]["ttft_p95"]["median"],
        "tpot_p95": perf["1"]["aggregate"]["tpot_p95"]["median"],
        "output_tok_per_s": perf["1"]["aggregate"]["output_tok_per_s"]["median"],
        "error_rate": 0.0,
        "error_flag": False,
    }

    assert_all_gone(read_pids(pid_file))


def test_engine_start_failure_leaves_no_summary(tmp_path, eval_data, stub_meta, monkeypatch):
    monkeypatch.setattr(engine_mod, "HEALTH_TIMEOUT_S", 2.0)
    cfg_path, pid_file = write_cfg(tmp_path, ["--fail-start", "--spawn-child"])

    with pytest.raises(EngineStartError):
        run_config(cfg_path, out_root=tmp_path / "results", limit=2)

    (run_dir,) = (tmp_path / "results").iterdir()
    assert not (run_dir / "summary.json").exists()
    assert not (run_dir / "meta.json").exists()
    pids = read_pids(pid_file)
    assert len(pids) == 2  # server and its own child: the whole tree must go
    assert_all_gone(pids)


def test_engine_exiting_before_healthy_fails_fast(tmp_path):
    cfg_path, _ = write_cfg(tmp_path, launch=False)
    cfg = load_config(cfg_path)
    cfg = type(cfg)(**{**cfg.__dict__, "launch": [sys.executable, "-c", "import sys; sys.exit(3)"]})
    start = time.monotonic()
    with pytest.raises(EngineStartError, match="exit"):
        with Engine(cfg, tmp_path / "engine.log"):
            pass
    assert time.monotonic() - start < 30


def test_engine_refuses_when_port_already_serving(tmp_path):
    cfg_path, pid_file = write_cfg(tmp_path)
    cfg = load_config(cfg_path)
    with Engine(cfg, tmp_path / "first.log") as first:
        assert first.pid is not None
        with pytest.raises(EngineStartError, match="already"):
            with Engine(cfg, tmp_path / "second.log"):
                pass
    assert_all_gone(read_pids(pid_file))


@pytest.mark.parametrize("phases", [{"quality", "perf"}, {"perf"}])
def test_reasoning_leak_aborts_run(tmp_path, eval_data, stub_meta, phases):
    cfg_path, pid_file = write_cfg(tmp_path, ["--reasoning", "--tokens", "4"])

    with pytest.raises(ReasoningLeakError):
        run_config(cfg_path, out_root=tmp_path / "results", phases=phases, limit=3)

    (run_dir,) = (tmp_path / "results").iterdir()
    assert not (run_dir / "summary.json").exists()
    assert (run_dir / "meta.json").exists()
    assert_all_gone(read_pids(pid_file))


def test_all_requests_failing_aborts_run(tmp_path, eval_data, stub_meta):
    # no launch and no health_url: nothing to check; every request is refused by the closed port
    cfg_path, _ = write_cfg(tmp_path, launch=False, health_url=None)

    with pytest.raises(RunAbortedError, match="3/3"):
        run_config(cfg_path, out_root=tmp_path / "results", phases={"quality"}, limit=3)

    (run_dir,) = (tmp_path / "results").iterdir()
    assert not (run_dir / "summary.json").exists()
    assert not (run_dir / "quality_summary.json").exists()


def test_errored_quality_items_score_zero():
    items = make_items(2, "q")
    ok = RequestRecord(request_uid="a", item_id="q0", phase="quality", concurrency=1, repetition=0, index=0,
                       warmup=False, content="Yes.", status=200)
    failed = RequestRecord(request_uid="b", item_id="q1", phase="quality", concurrency=1, repetition=0, index=1,
                           warmup=False, content="Paris", error="HTTP 500: boom", status=500)
    assert score_quality([ok, failed], items) == {
        "q0": {"em": 1.0, "f1": 1.0, "prediction": "Yes"},
        "q1": {"em": 0.0, "f1": 0.0, "prediction": ""},
    }


@pytest.mark.parametrize("die_after", [2, 6])  # during the quality phase / during the first perf rep
def test_engine_crash_mid_run_aborts(tmp_path, eval_data, stub_meta, capsys, die_after):
    cfg_path, pid_file = write_cfg(tmp_path, ["--die-after", str(die_after)], concurrency=[1])

    code = cli_main(["run", str(cfg_path), "--limit", "3", "--out", str(tmp_path / "results")])

    assert code == 1
    assert "EngineCrashedError" in capsys.readouterr().err
    (run_dir,) = (tmp_path / "results").iterdir()
    assert not (run_dir / "summary.json").exists()
    assert_all_gone(read_pids(pid_file))


def test_engine_check_alive_raises_after_exit(tmp_path):
    cfg_path, pid_file = write_cfg(tmp_path, ["--die-after", "1"])
    cfg = load_config(cfg_path)
    with Engine(cfg, tmp_path / "engine.log") as engine:
        engine.check_alive()
        httpx.post(f"{cfg.base_url}/chat/completions", json={"messages": [], "max_tokens": 2}, trust_env=False)
        deadline = time.monotonic() + 10
        with pytest.raises(EngineCrashedError):
            while time.monotonic() < deadline:
                engine.check_alive()
                time.sleep(0.1)
    assert_all_gone(read_pids(pid_file))


def test_teardown_kills_orphans_of_an_exited_engine(tmp_path):
    # the root exits by itself (like `ollama serve`) and leaves its child running: teardown must still kill it
    cfg_path, pid_file = write_cfg(tmp_path, ["--die-after", "1", "--spawn-child"])
    cfg = load_config(cfg_path)
    with Engine(cfg, tmp_path / "engine.log") as engine:
        server_pid, child_pid = read_pids(pid_file)
        httpx.post(f"{cfg.base_url}/chat/completions", json={"messages": [], "max_tokens": 2}, trust_env=False)
        assert_all_gone([engine.pid, server_pid])
        assert psutil.pid_exists(child_pid)  # orphaned, still holding whatever it holds
    assert_all_gone([child_pid])


def test_normalize_argv_only_on_windows(monkeypatch):
    argv = ["bin/llama.cpp/llama-server.exe", "-m", "models/x.gguf"]
    monkeypatch.setattr(os, "name", "nt")
    assert normalize_argv(argv) == [os.path.normpath(argv[0]), "-m", "models/x.gguf"]
    assert normalize_argv(["python", "-V"]) == ["python", "-V"]
    monkeypatch.setattr(os, "name", "posix")
    assert normalize_argv(argv) == argv


def test_cli_run_parses_phases_and_limit(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("bench.cli.run_config", lambda *a, **kw: calls.append((a, kw)) or tmp_path)
    assert cli_main(["run", "cfg.yaml", "--phases", "perf", "--limit", "3"]) == 0
    (args, kwargs), = calls
    assert args == (Path("cfg.yaml"),)
    assert kwargs["phases"] == {"perf"} and kwargs["limit"] == 3
    with pytest.raises(SystemExit):
        cli_main(["run", "cfg.yaml", "--phases", "quality,bogus"])


@pytest.mark.parametrize(
    "error",
    [EngineStartError("boom"), EngineCrashedError("crash"), ReasoningLeakError("leak"), RunAbortedError("errs")],
)
def test_cli_run_exits_nonzero_on_aborted_run(monkeypatch, capsys, error):
    def fail(*a, **kw):
        raise error

    monkeypatch.setattr("bench.cli.run_config", fail)
    assert cli_main(["run", "cfg.yaml"]) == 1
    assert str(error) in capsys.readouterr().err

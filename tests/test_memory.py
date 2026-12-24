import os
import subprocess
import sys
import time

import pytest

from bench.memory import NullSampler, WindowsGpuSampler, make_sampler

RESULT_KEYS = {"baseline_mb", "peak_mb", "peak_delta_mb", "samples", "interval_s", "source"}


def test_null_sampler_shape():
    sampler = make_sampler("none")
    assert isinstance(sampler, NullSampler)
    sampler.start()
    result = sampler.stop()
    assert RESULT_KEYS <= set(result)
    assert result["source"] == "none"
    assert result["baseline_mb"] == 0
    assert result["peak_mb"] == 0
    assert result["peak_delta_mb"] == 0
    assert result["samples"] == 0


def test_make_sampler_rejects_unknown_kind():
    with pytest.raises(ValueError, match="nvidia"):
        make_sampler("nvidia")


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows performance counters")
def test_windows_sampler_collects_at_least_2hz():
    sampler = make_sampler("windows_gpu")
    assert isinstance(sampler, WindowsGpuSampler)
    sampler.start()  # blocks for the baseline window
    time.sleep(2.0)
    result = sampler.stop()
    assert RESULT_KEYS <= set(result)
    assert result["source"] == "windows_gpu"
    assert result["samples"] >= 8
    assert result["errors"] == 0
    assert result["peak_mb"] >= result["baseline_mb"] >= 0
    assert result["peak_delta_mb"] == pytest.approx(result["peak_mb"] - result["baseline_mb"])
    assert len(result["counters"]) == 2
    assert result["peak_rss_mb"] is None  # set_pid was never called


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows performance counters")
def test_windows_sampler_tracks_process_tree_rss():
    child = subprocess.Popen([sys.executable, "-c", "import time; x = bytearray(60_000_000); time.sleep(5)"])
    try:
        sampler = WindowsGpuSampler(interval_s=0.1, baseline_s=0.2)
        sampler.start()
        sampler.set_pid(child.pid)
        time.sleep(1.0)
        result = sampler.stop()
    finally:
        child.kill()
        child.wait()
    assert result["peak_rss_mb"] is not None and result["peak_rss_mb"] > 50


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows performance counters")
def test_windows_sampler_tolerates_dead_pid_and_stops_cleanly():
    sampler = WindowsGpuSampler(interval_s=0.05, baseline_s=0.1)
    sampler.start()
    sampler.set_pid(2**22 + 12345)  # almost certainly not a live process
    time.sleep(0.3)
    result = sampler.stop()
    assert result["samples"] >= 3
    assert result["peak_rss_mb"] in (None, 0)
    assert not sampler._thread.is_alive()


def test_stop_without_start_does_not_raise():
    result = WindowsGpuSampler().stop()
    assert result["samples"] == 0
    assert result["source"] == "windows_gpu"

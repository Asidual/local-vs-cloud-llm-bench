"""Memory samplers: GPU memory via Windows performance counters, plus process-tree RSS.

On a unified-memory APU the model lives partly in the BIOS carve-out ("Dedicated Usage") and
partly in system RAM mapped for the GPU ("Shared Usage"); we report the sum of both over all
GPU adapters, in MB (1 MB = 1,048,576 bytes).
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Protocol

import psutil

MB = 1024 * 1024
GPU_COUNTER_PATHS = (
    r"\GPU Adapter Memory(*)\Dedicated Usage",
    r"\GPU Adapter Memory(*)\Shared Usage",
)


class MemorySampler(Protocol):
    def start(self) -> None: ...

    def set_pid(self, pid: int) -> None: ...

    def stop(self) -> dict: ...


class NullSampler:
    """Used when no memory source is configured (e.g. hosted APIs)."""

    def start(self) -> None:
        pass

    def set_pid(self, pid: int) -> None:
        pass

    def stop(self) -> dict:
        return {
            "baseline_mb": 0,
            "peak_mb": 0,
            "peak_delta_mb": 0,
            "peak_rss_mb": None,
            "samples": 0,
            "errors": 0,
            "interval_s": 0,
            "source": "none",
            "counters": [],
        }


class WindowsGpuSampler:
    """Samples GPU adapter memory (and optionally a process tree's RSS) in a background thread.

    `start()` blocks for `baseline_s` seconds so the caller gets a baseline taken before the
    workload starts; sampling then continues until `stop()`. `samples` counts every sample
    (baseline window included) and `peak_mb` is the maximum over all of them, so
    `peak_mb >= baseline_mb` always holds. The thread never raises: failed samples are counted
    in `errors`.
    """

    source = "windows_gpu"

    def __init__(self, interval_s: float = 0.25, baseline_s: float = 2.0):
        self.interval_s = interval_s
        self.baseline_s = baseline_s
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._query = None
        self._counters: list = []
        self._gpu_samples: list[float] = []
        self._baseline_mb = 0.0
        self._peak_mb = 0.0
        self._peak_rss_mb: float | None = None
        self._pid: int | None = None
        self._errors = 0
        self._last_error: str | None = None

    def start(self) -> None:
        try:
            import win32pdh

            self._pdh = win32pdh
            self._query = win32pdh.OpenQuery()
            self._counters = [win32pdh.AddEnglishCounter(self._query, path) for path in GPU_COUNTER_PATHS]
            win32pdh.CollectQueryData(self._query)
        except Exception as exc:  # no counters on this platform: report, don't crash the run
            self._record_error(exc)
            self._query = None
            return
        self._thread = threading.Thread(target=self._run, name="gpu-mem-sampler", daemon=True)
        self._thread.start()
        time.sleep(self.baseline_s)
        samples = list(self._gpu_samples)
        self._baseline_mb = sum(samples) / len(samples) if samples else 0.0

    def set_pid(self, pid: int) -> None:
        """Track peak RSS of this process and all of its descendants."""
        self._pid = pid

    def stop(self) -> dict:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self._query is not None:
            try:
                self._pdh.CloseQuery(self._query)
            except Exception as exc:
                self._record_error(exc)
            self._query = None
        samples = len(self._gpu_samples)
        peak = max(self._peak_mb, self._baseline_mb)
        result = {
            "baseline_mb": self._baseline_mb,
            "peak_mb": peak,
            "peak_delta_mb": peak - self._baseline_mb,
            "peak_rss_mb": self._peak_rss_mb,
            "samples": samples,
            "errors": self._errors,
            "interval_s": self.interval_s,
            "source": self.source,
            "counters": list(GPU_COUNTER_PATHS),
        }
        if self._last_error:
            result["last_error"] = self._last_error
        return result

    def _record_error(self, exc: Exception) -> None:
        self._errors += 1
        self._last_error = f"{type(exc).__name__}: {exc}"

    def _run(self) -> None:
        next_tick = time.monotonic()
        while not self._stop_event.is_set():
            self._sample_gpu()
            self._sample_rss()
            next_tick += self.interval_s
            self._stop_event.wait(max(0.0, next_tick - time.monotonic()))

    def _sample_gpu(self) -> None:
        try:
            self._pdh.CollectQueryData(self._query)
            total_bytes = 0
            for counter in self._counters:
                values = self._pdh.GetFormattedCounterArray(counter, self._pdh.PDH_FMT_LARGE)
                total_bytes += sum(values.values())
            mb = total_bytes / MB
        except Exception as exc:
            self._record_error(exc)
            return
        self._gpu_samples.append(mb)
        self._peak_mb = max(self._peak_mb, mb)

    def _sample_rss(self) -> None:
        pid = self._pid
        if pid is None:
            return
        try:
            procs = [psutil.Process(pid)]
            procs += procs[0].children(recursive=True)
        except psutil.Error:
            return  # root process is gone; keep the peak seen so far
        total = 0
        for proc in procs:
            try:
                total += proc.memory_info().rss
            except psutil.Error:
                continue  # exited mid-sample
        mb = total / MB
        if self._peak_rss_mb is None or mb > self._peak_rss_mb:
            self._peak_rss_mb = mb


def make_sampler(kind: str) -> MemorySampler:
    if kind == "none":
        return NullSampler()
    if kind == "windows_gpu":
        return WindowsGpuSampler()
    raise ValueError(f"unknown memory sampler {kind!r}, expected 'windows_gpu' or 'none'")

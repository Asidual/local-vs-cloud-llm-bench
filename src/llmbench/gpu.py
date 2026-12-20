"""GPU memory sampling with nvidia-smi, in a background thread.

The peak is the whole card's used memory (weights, KV cache, CUDA context and anything else
running), sampled every ``interval`` seconds; short spikes between samples can be missed.
Without nvidia-smi (no NVIDIA GPU, or a hosted API) the sampler records nothing.
"""

from __future__ import annotations

import shutil
import subprocess
import threading


def _query(fields: str) -> list[str] | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return lines or None


def gpu_info() -> list[dict[str, str]]:
    info = []
    for ln in _query("name,memory.total,driver_version") or []:
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) == 3:
            info.append({"name": parts[0], "memory_total_mib": parts[1], "driver": parts[2]})
    return info


def memory_used_mib() -> int | None:
    """Used memory of the first GPU, in MiB."""
    lines = _query("memory.used")
    if not lines:
        return None
    try:
        return int(float(lines[0]))
    except ValueError:
        return None


class GpuSampler:
    def __init__(self, interval: float = 0.25, reader=memory_used_mib):
        self.interval = interval
        self._read = reader
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.baseline: int | None = None
        self.peak: int | None = None

    def _loop(self) -> None:
        while not self._stop.is_set():
            v = self._read()
            if v is not None and (self.peak is None or v > self.peak):
                self.peak = v
            self._stop.wait(self.interval)

    def __enter__(self) -> "GpuSampler":
        self.baseline = self._read()
        self.peak = self.baseline
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    def result(self) -> dict[str, int | None]:
        return {"gpu_mem_baseline_mib": self.baseline, "gpu_mem_peak_mib": self.peak}

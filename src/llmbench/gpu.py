"""GPU sampling with nvidia-smi, in a background thread: memory, power, SM clock, temperature.

One ``nvidia-smi`` call per sample, every ``interval`` seconds, on the first GPU.

- Memory is the whole card's used memory (weights, KV cache, CUDA context and anything else
  running); short spikes between samples can be missed.
- Energy is the trapezoid integral of the power readings over the sample times, which span the
  level to within one interval. Power is the board power ``nvidia-smi`` reports, not the wall.
- The SM clock is summarised by its median as well as its range, because the first and last
  samples of a level can fall on an idle GPU: a median well below the maximum means the clock
  stayed low for much of the level (thermal or power throttling).

Without nvidia-smi (no NVIDIA GPU, or a hosted API) the sampler records nothing.
"""

from __future__ import annotations

import shutil
import statistics
import subprocess
import threading
import time
from typing import Any, Callable

SAMPLE_FIELDS = "memory.used,power.draw,clocks.sm,temperature.gpu"
SAMPLE_KEYS = ("mem_mib", "power_w", "sm_clock_mhz", "temp_c")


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


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None  # "[N/A]", "[Not Supported]"


def parse_sample(line: str) -> dict[str, float | None] | None:
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != len(SAMPLE_KEYS):
        return None
    sample = dict(zip(SAMPLE_KEYS, (_number(p) for p in parts)))
    if all(v is None for v in sample.values()):
        return None
    return sample


def read_sample() -> dict[str, float | None] | None:
    """One reading of the first GPU, or None without nvidia-smi."""
    lines = _query(SAMPLE_FIELDS)
    return parse_sample(lines[0]) if lines else None


def _values(samples: list[tuple[float, dict]], key: str) -> list[float]:
    return [s[key] for _, s in samples if s.get(key) is not None]


def _trapezoid(points: list[tuple[float, float]]) -> float | None:
    if len(points) < 2:
        return None
    return sum((t1 - t0) * (p0 + p1) / 2 for (t0, p0), (t1, p1) in zip(points, points[1:]))


def _int(x: float | None) -> int | None:
    return None if x is None else int(x)


class GpuSampler:
    def __init__(self, interval: float = 0.25,
                 reader: Callable[[], dict[str, float | None] | None] = read_sample,
                 clock: Callable[[], float] = time.monotonic):
        self.interval = interval
        self._read = reader
        self._clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.samples: list[tuple[float, dict[str, float | None]]] = []

    def record(self) -> None:
        """Take one reading now."""
        sample = self._read()
        if sample is not None:
            self.samples.append((self._clock(), sample))

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self.record()

    def __enter__(self) -> "GpuSampler":
        self.record()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    def result(self) -> dict[str, Any]:
        mem = _values(self.samples, "mem_mib")
        power = _values(self.samples, "power_w")
        clocks = _values(self.samples, "sm_clock_mhz")
        temps = _values(self.samples, "temp_c")
        energy = _trapezoid([(t, s["power_w"]) for t, s in self.samples if s.get("power_w") is not None])
        return {
            "gpu_mem_baseline_mib": _int(mem[0]) if mem else None,
            "gpu_mem_peak_mib": _int(max(mem)) if mem else None,
            "gpu_power_mean_w": round(statistics.fmean(power), 1) if power else None,
            "gpu_power_peak_w": max(power) if power else None,
            "gpu_energy_j": round(energy, 1) if energy is not None else None,
            "gpu_sm_clock_min_mhz": _int(min(clocks)) if clocks else None,
            "gpu_sm_clock_median_mhz": _int(statistics.median(clocks)) if clocks else None,
            "gpu_sm_clock_max_mhz": _int(max(clocks)) if clocks else None,
            "gpu_temp_peak_c": _int(max(temps)) if temps else None,
            "gpu_samples": len(self.samples),
        }

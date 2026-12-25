"""Runs the concurrency levels against one target and writes the run file.

Load model: closed loop. At concurrency ``c``, ``c`` workers each send a request, wait for
it to finish and send the next, until the level's requests are used up. The level's wall
time runs from the first request to the last completion, so the tail (fewer than ``c``
requests in flight at the end) is included; with ``requests >= 4 * c`` it stays small.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from llmbench import __version__
from llmbench.client import stream_chat
from llmbench.config import Target
from llmbench.gpu import GpuSampler, gpu_info
from llmbench.metrics import RequestResult, summarize
from llmbench.prompts import prompt_set_sha256


@dataclass
class BenchParams:
    concurrency: list[int]
    requests_min: int = 16
    requests_per_slot: int = 4
    max_tokens: int = 256
    temperature: float = 0.0
    seed: int | None = 0
    warmup: int = 2
    timeout_s: float = 600.0
    repeats: int = 1
    # How users arrive in a level. "ramp": user k of c starts after k * ramp_s / c seconds, as
    # people do; "burst": all start at the same instant (the worst case, measured apart). The
    # CLI defaults to a 5 s ramp; the library to no delay.
    arrival: str = "burst"
    ramp_s: float = 0.0

    def __post_init__(self) -> None:
        if self.arrival not in ("ramp", "burst"):
            raise ValueError(f"arrival must be 'ramp' or 'burst', got {self.arrival!r}")

    def requests_for(self, c: int) -> int:
        return max(self.requests_min, self.requests_per_slot * c)

    def start_delays(self, c: int) -> list[float]:
        if self.arrival == "burst":
            return [0.0] * c
        return [k * self.ramp_s / c for k in range(c)]


async def run_level(
    client: httpx.AsyncClient,
    target: Target,
    prompts: list[dict],
    concurrency: int,
    n_requests: int,
    params: BenchParams,
) -> tuple[list[RequestResult], float]:
    queue: asyncio.Queue[int] = asyncio.Queue()
    for i in range(n_requests):
        queue.put_nowait(i)
    results: list[RequestResult | None] = [None] * n_requests

    async def worker(delay: float) -> None:
        if delay:
            await asyncio.sleep(delay)
        while True:
            try:
                i = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            p = prompts[i % len(prompts)]
            results[i] = await stream_chat(
                client, target, p["id"], p["messages"],
                max_tokens=params.max_tokens, temperature=params.temperature, seed=params.seed,
            )

    t0 = time.perf_counter()
    workers = min(concurrency, n_requests)
    await asyncio.gather(*(worker(d) for d in params.start_delays(concurrency)[:workers]))
    wall = time.perf_counter() - t0
    return [r for r in results if r is not None], wall


def energy_per_token(summary: dict[str, Any]) -> float | None:
    """GPU joules per output token over a level; None without power readings or tokens."""
    energy, tokens = summary.get("gpu_energy_j"), summary.get("output_tokens")
    if energy is None or not tokens:
        return None
    return round(energy / tokens, 4)


async def run_target(
    target: Target,
    prompts: list[dict],
    params: BenchParams,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
    sampler_factory: Callable[[], GpuSampler] = GpuSampler,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    limits = httpx.Limits(max_connections=max(params.concurrency) + 4, max_keepalive_connections=None)
    timeout = httpx.Timeout(params.timeout_s, connect=10.0)
    async with httpx.AsyncClient(limits=limits, timeout=timeout, transport=transport) as client:
        for i in range(params.warmup):
            p = prompts[i % len(prompts)]
            r = await stream_chat(client, target, p["id"], p["messages"], max_tokens=32,
                                  temperature=params.temperature, seed=params.seed)
            if r.error:
                raise RuntimeError(f"{target.name}: warm-up request failed: {r.error}")
        log(f"[{target.name}] warm-up done ({params.warmup} requests)")

        levels = []
        for c in params.concurrency:
            n = params.requests_for(c)
            log(f"[{target.name}] concurrency {c}: {n} requests ...")
            with sampler_factory() as sampler:
                results, wall = await run_level(client, target, prompts, c, n, params)
            summary = summarize(results, c, wall) | sampler.result()
            summary["gpu_j_per_output_token"] = energy_per_token(summary)
            log(
                f"[{target.name}] c={c}: TTFT p50 {summary['ttft_ms']['p50']} ms, "
                f"TPOT p50 {summary['tpot_ms']['p50']} ms, "
                f"{summary['output_tok_per_s']} tok/s, errors {summary['errors']}"
            )
            levels.append({"summary": summary, "requests": [r.to_dict() for r in results]})
    return {"levels": levels}


def _git_state(cwd: Path) -> dict[str, Any]:
    def git(*args: str) -> str | None:
        try:
            return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                                  timeout=5, check=True).stdout.strip()
        except (subprocess.SubprocessError, OSError):
            return None

    status = git("status", "--porcelain", "--", ".", ":(exclude)results")
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(status) if status is not None else None}


def _cpu_name() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def _ram_gib() -> float | None:
    if sys.platform == "win32":
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        st = MemStatus()
        st.dwLength = ctypes.sizeof(MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return round(st.ullTotalPhys / 2**30, 1)
        return None
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError, AttributeError):
        return None


def host_info() -> dict[str, Any]:
    return {
        "os": platform.platform(),
        "cpu": _cpu_name(),
        "ram_gib": _ram_gib(),
        "gpus": gpu_info(),
        "python": platform.python_version(),
    }


def build_run_file(target: Target, prompts: list[dict], params: BenchParams,
                   body: dict[str, Any], started_at: datetime, repo: Path,
                   repeat: int = 1) -> dict[str, Any]:
    suffix = ("_burst" if params.arrival == "burst" else "") + (f"_r{repeat}" if params.repeats > 1 else "")
    return {
        "schema": 1,
        "llmbench_version": __version__,
        "run_id": f"{started_at:%Y%m%dT%H%M%SZ}_{target.name}{suffix}",
        "started_at": started_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git": _git_state(repo),
        "host": host_info(),
        "target": target.describe(),
        "params": {
            "concurrency": params.concurrency,
            "requests_per_level": {str(c): params.requests_for(c) for c in params.concurrency},
            "max_tokens": params.max_tokens,
            "temperature": params.temperature,
            "seed": params.seed,
            "warmup": params.warmup,
            "prompt_count": len(prompts),
            "prompt_set_sha256": prompt_set_sha256(prompts),
            "repeat": repeat,
            "repeats": params.repeats,
            "arrival": params.arrival,
            "ramp_s": params.ramp_s if params.arrival == "ramp" else 0.0,
        },
        **body,
    }


def write_run_file(run: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{run['run_id']}.json"
    path.write_text(json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def now_utc() -> datetime:
    return datetime.now(timezone.utc)

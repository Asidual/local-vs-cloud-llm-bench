"""Run metadata: everything needed to reproduce (or distrust) a result."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata as importlib_metadata
from pathlib import Path

import psutil

from bench import dataset
from bench.config import BackendConfig
from bench.engine import normalize_argv

REPO_ROOT = Path(__file__).resolve().parent.parent
HASH_CHUNK = 1024 * 1024
CACHE_NAME = ".sha256-cache.json"

_HARDWARE_PS = (
    "$gpus = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion); "
    "[ordered]@{"
    "cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name); "
    "gpus = $gpus; "
    "ram_bytes = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"
    "} | ConvertTo-Json -Compress -Depth 4"
)


def _run(cmd: list[str], timeout: float = 30) -> str:
    """Run a command and return its stripped output (stdout, or stderr if stdout is empty).

    Raises on a missing binary, timeout or non-zero exit.
    """
    proc = subprocess.run(normalize_argv(cmd), capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"exit code {proc.returncode}: {proc.stderr.strip()[:200]}")
    return (proc.stdout.strip() or proc.stderr.strip())


def model_sha256(path: str | Path) -> str:
    """SHA-256 of a model file, cached next to it keyed by absolute path, size and mtime."""
    path = Path(path).resolve()
    stat = path.stat()
    cache_path = path.parent / CACHE_NAME
    key = str(path)
    cache: dict = {}
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    entry = cache.get(key)
    if isinstance(entry, dict) and entry.get("size") == stat.st_size and entry.get("mtime_ns") == stat.st_mtime_ns:
        return entry["sha256"]

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK):
            digest.update(chunk)
    sha = digest.hexdigest()

    cache[key] = {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": sha}
    tmp = cache_path.with_name(CACHE_NAME + ".tmp")
    try:
        tmp.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        os.replace(tmp, cache_path)
    except OSError:
        pass  # a read-only model folder only costs a re-hash next time
    return sha


def _hardware(errors: list[str]) -> dict:
    hw: dict = {"cpu": None, "gpu": None, "gpu_driver": None, "gpus": [], "ram_gb": None, "os": platform.platform()}
    if sys.platform == "win32":
        try:
            raw = json.loads(_run(["powershell", "-NoProfile", "-Command", _HARDWARE_PS], timeout=60))
            gpus = raw.get("gpus") or []
            if isinstance(gpus, dict):  # ConvertTo-Json unwraps single-element arrays in some versions
                gpus = [gpus]
            hw["cpu"] = raw.get("cpu")
            hw["gpus"] = [{"name": g.get("Name"), "driver": g.get("DriverVersion")} for g in gpus]
            hw["gpu"] = "; ".join(str(g["name"]) for g in hw["gpus"]) or None
            hw["gpu_driver"] = "; ".join(str(g["driver"]) for g in hw["gpus"]) or None
            if raw.get("ram_bytes"):
                hw["ram_gb"] = round(int(raw["ram_bytes"]) / 1024**3, 1)
            hw["os"] = f"{platform.system()} {platform.version()}"
        except Exception as exc:
            errors.append(f"hardware (CIM): {type(exc).__name__}: {exc}")
    else:
        hw["cpu"] = platform.processor() or platform.machine()
        hw["ram_gb"] = round(psutil.virtual_memory().total / 1024**3, 1)
    if hw["ram_gb"] is None:
        hw["ram_gb"] = round(psutil.virtual_memory().total / 1024**3, 1)
    return hw


def _power(errors: list[str]) -> dict:
    power: dict = {"plan": None, "plugged_in": None}
    if sys.platform == "win32":
        try:
            power["plan"] = _run(["powercfg", "/getactivescheme"])
        except Exception as exc:
            errors.append(f"power plan: {type(exc).__name__}: {exc}")
    try:
        battery = psutil.sensors_battery()
        power["plugged_in"] = None if battery is None else bool(battery.power_plugged)
    except Exception as exc:
        errors.append(f"battery: {type(exc).__name__}: {exc}")
    return power


def _git(errors: list[str]) -> tuple[str | None, bool | None]:
    try:
        sha = _run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"])
        status = _run(
            ["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--", ".", ":(exclude)results", ":(exclude)data"]
        )
        return sha, bool(status)
    except Exception as exc:
        errors.append(f"git: {type(exc).__name__}: {exc}")
        return None, None


def _bench_version() -> str:
    try:
        return importlib_metadata.version("bench")
    except importlib_metadata.PackageNotFoundError:
        return "unknown"


def collect_meta(cfg: BackendConfig, extra: dict) -> dict:
    """Collect run metadata. Never raises: failures become None values plus entries in `errors`."""
    errors: list[str] = []

    sha, dirty = _git(errors)

    engine_version = None
    if cfg.version_cmd:
        try:
            engine_version = _run(list(cfg.version_cmd)) or None
        except Exception as exc:
            errors.append(f"version_cmd {cfg.version_cmd!r}: {type(exc).__name__}: {exc}")

    model_hash = None
    if cfg.model_file:
        try:
            model_hash = model_sha256(cfg.model_file)
        except Exception as exc:
            errors.append(f"model_file {cfg.model_file!r}: {type(exc).__name__}: {exc}")

    return {
        "config": dataclasses.asdict(cfg),
        "harness_git_sha": sha,
        "harness_dirty": dirty,
        "engine_version": engine_version,
        "model_file": cfg.model_file,
        "model_sha256": model_hash,
        "hardware": _hardware(errors),
        "power": _power(errors),
        "python": sys.version,
        "bench_version": _bench_version(),
        "dataset_revision": dataset.REVISION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "extra": extra,
        "errors": errors,
    }

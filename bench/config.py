"""Backend configuration: one YAML file per backend, validated into a frozen dataclass."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml

PLACEMENTS = ("local", "gpu", "api")
MEMORY_SAMPLERS = ("windows_gpu", "none")
REQUIRED_KEYS = ("id", "placement", "engine", "base_url", "model")


@dataclass(frozen=True)
class BackendConfig:
    id: str
    placement: Literal["local", "gpu", "api"]
    engine: str
    base_url: str
    model: str
    api_key_env: str | None = None
    launch: list[str] | None = None
    launch_env: dict[str, str] = field(default_factory=dict)
    health_url: str | None = None
    model_file: str | None = None
    extra_body: dict = field(default_factory=dict)
    perf_extra_body: dict = field(default_factory=dict)
    concurrency: list[int] = field(default_factory=lambda: [1, 8, 32])
    repetitions: int = 3
    quality_concurrency: int = 1
    memory_sampler: Literal["windows_gpu", "none"] = "none"
    version_cmd: list[str] | None = None


def _require_type(data: dict[str, Any], key: str, expected: type | tuple, label: str) -> None:
    value = data.get(key)
    if value is not None and (not isinstance(value, expected) or isinstance(value, bool) and expected is int):
        raise ValueError(f"invalid '{key}': expected {label}, got {value!r}")


def load_config(path: str | Path) -> BackendConfig:
    """Load and validate a backend config. Raises ValueError naming the offending key."""
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: config must be a YAML mapping")

    for key in REQUIRED_KEYS:
        if key not in data or data[key] in (None, ""):
            raise ValueError(f"{path}: missing required key '{key}'")

    unknown = set(data) - set(BackendConfig.__dataclass_fields__)
    if unknown:
        raise ValueError(f"{path}: unknown key(s): {', '.join(sorted(unknown))}")

    if data["placement"] not in PLACEMENTS:
        raise ValueError(f"invalid 'placement': {data['placement']!r}, expected one of {PLACEMENTS}")
    if data.get("memory_sampler", "none") not in MEMORY_SAMPLERS:
        raise ValueError(
            f"invalid 'memory_sampler': {data['memory_sampler']!r}, expected one of {MEMORY_SAMPLERS}"
        )

    for key in ("id", "engine", "base_url", "model"):
        _require_type(data, key, str, "a string")
    for key in ("api_key_env", "health_url", "model_file"):
        _require_type(data, key, str, "a string")
    for key in ("launch_env", "extra_body", "perf_extra_body"):
        _require_type(data, key, dict, "a mapping")
    for key in ("launch", "version_cmd", "concurrency"):
        _require_type(data, key, list, "a list")
    for key in ("repetitions", "quality_concurrency"):
        _require_type(data, key, int, "an integer")

    if "concurrency" in data and data["concurrency"] is not None:
        levels = data["concurrency"]
        if not levels or any(not isinstance(n, int) or isinstance(n, bool) or n < 1 for n in levels):
            raise ValueError(f"invalid 'concurrency': expected non-empty list of positive integers, got {levels!r}")
    for key in ("repetitions", "quality_concurrency"):
        if data.get(key) is not None and data[key] < 1:
            raise ValueError(f"invalid '{key}': must be >= 1, got {data[key]!r}")

    # Drop explicit nulls so dataclass defaults apply.
    return BackendConfig(**{k: v for k, v in data.items() if v is not None})

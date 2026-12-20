"""Targets file: which servers to measure, and how they were started.

Example (``targets.toml``)::

    [[target]]
    name = "llamacpp-q4"
    runtime = "llama.cpp"
    base_url = "http://127.0.0.1:8080/v1"
    model = "llama-3.1-8b-instruct"
    quant = "Q4_K_M"
    server_cmd = "llama-server -m models/...gguf -ngl 99 -c 16384 --parallel 32"

``server_cmd`` and ``notes`` start nothing: they are copied into every run file, so a
result always says how its server was configured.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any


@dataclass
class Target:
    name: str
    base_url: str
    model: str
    runtime: str = ""
    quant: str = ""
    api_key_env: str = ""
    server_cmd: str = ""
    notes: str = ""
    extra_body: dict[str, Any] = field(default_factory=dict)

    def headers(self) -> dict[str, str]:
        if not self.api_key_env:
            return {}
        key = os.environ.get(self.api_key_env)
        if not key:
            raise RuntimeError(
                f"target {self.name!r}: environment variable {self.api_key_env} is not set"
            )
        return {"Authorization": f"Bearer {key}"}

    def describe(self) -> dict[str, Any]:
        """What goes into the run file (the name of the key variable, never the key)."""
        return {f.name: getattr(self, f.name) for f in fields(self)}


_KNOWN = {f.name for f in fields(Target)}


def load_targets(path: str | Path) -> list[Target]:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    raw = data.get("target", [])
    if not raw:
        raise ValueError(f"{path}: no [[target]] entries")
    targets = []
    for i, entry in enumerate(raw):
        unknown = set(entry) - _KNOWN
        if unknown:
            raise ValueError(f"{path}: target #{i + 1} has unknown keys {sorted(unknown)}")
        for key in ("name", "base_url", "model"):
            if not entry.get(key):
                raise ValueError(f"{path}: target #{i + 1} is missing {key!r}")
        targets.append(Target(**entry))
    names = [t.name for t in targets]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"{path}: duplicate target names {sorted(dupes)}")
    return targets

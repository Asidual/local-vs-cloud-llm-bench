import hashlib
import json
import sys
from pathlib import Path

from bench import dataset
from bench.config import BackendConfig
from bench.meta import collect_meta, model_sha256

META_KEYS = {
    "config", "harness_git_sha", "harness_dirty", "engine_version", "model_file", "model_sha256",
    "hardware", "power", "python", "bench_version", "dataset_revision", "timestamp_utc", "extra", "errors",
}


def make_cfg(**overrides) -> BackendConfig:
    base = dict(id="t", placement="local", engine="llamacpp", base_url="http://x/v1", model="m")
    base.update(overrides)
    return BackendConfig(**base)


def test_collect_meta_keys_and_hash_cache(tmp_path, monkeypatch):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"hello gguf" * 1000)
    expected = hashlib.sha256(model.read_bytes()).hexdigest()
    cfg = make_cfg(model_file=str(model), version_cmd=[sys.executable, "-c", "print('v1')"])

    meta = collect_meta(cfg, {"run": 1})
    assert META_KEYS <= set(meta)
    assert meta["engine_version"] == "v1"
    assert meta["model_sha256"] == expected
    assert meta["model_file"] == str(model)
    assert meta["extra"] == {"run": 1}
    assert meta["config"]["id"] == "t"
    assert meta["dataset_revision"] == dataset.REVISION
    assert meta["timestamp_utc"].endswith("Z") or "+00:00" in meta["timestamp_utc"]
    assert {"cpu", "gpu", "gpu_driver", "ram_gb", "os"} <= set(meta["hardware"])
    assert {"plan", "plugged_in"} <= set(meta["power"])
    json.dumps(meta)  # must be serialisable as run metadata

    # Second call must come from the cache, not re-hash.
    def boom(*args, **kwargs):
        raise AssertionError("hashed again")

    monkeypatch.setattr(hashlib, "sha256", boom)
    assert collect_meta(cfg, {})["model_sha256"] == expected
    assert (tmp_path / ".sha256-cache.json").exists()


def test_hash_cache_invalidated_when_file_changes(tmp_path):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"a" * 100)
    first = model_sha256(model)
    model.write_bytes(b"b" * 100)
    assert model_sha256(model) == hashlib.sha256(b"b" * 100).hexdigest() != first


def test_collect_meta_survives_missing_commands(tmp_path):
    cfg = make_cfg(version_cmd=["definitely-not-a-real-binary-xyz", "--version"], model_file=str(tmp_path / "nope.gguf"))
    meta = collect_meta(cfg, {})
    assert meta["engine_version"] is None
    assert meta["model_sha256"] is None
    assert any("version_cmd" in e for e in meta["errors"])
    assert any("model_file" in e for e in meta["errors"])


def test_collect_meta_without_model_file_or_version_cmd():
    meta = collect_meta(make_cfg(), {})
    assert meta["engine_version"] is None
    assert meta["model_file"] is None
    assert meta["model_sha256"] is None
    assert meta["errors"] == []


def test_version_cmd_accepts_relative_forward_slash_path(tmp_path, monkeypatch):
    # configs use "bin/tool.exe"-style paths; Windows CreateProcess needs them normalised.
    python = Path(sys.executable)
    monkeypatch.chdir(python.parent.parent)
    cfg = make_cfg(version_cmd=[f"{python.parent.name}/{python.name}", "-c", "print('rel')"])
    meta = collect_meta(cfg, {})
    assert meta["engine_version"] == "rel"

from pathlib import Path
from urllib.parse import urlparse

import pytest

from bench.config import BackendConfig, load_config

REPO_ROOT = Path(__file__).resolve().parent.parent


def write_yaml(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "cfg.yaml"
    path.write_text(text, encoding="utf-8")
    return path


MINIMAL = """\
id: test
placement: local
engine: llamacpp
base_url: http://127.0.0.1:8081/v1
model: some-model
"""


def test_load_minimal_config_fills_defaults(tmp_path):
    cfg = load_config(write_yaml(tmp_path, MINIMAL))
    assert isinstance(cfg, BackendConfig)
    assert cfg.concurrency == [1, 8, 32]
    assert cfg.repetitions == 3
    assert cfg.quality_concurrency == 1
    assert cfg.extra_body == {}
    assert cfg.perf_extra_body == {}
    assert cfg.memory_sampler == "none"
    assert cfg.launch is None


def test_missing_required_key_names_it(tmp_path):
    text = "\n".join(line for line in MINIMAL.splitlines() if not line.startswith("base_url"))
    with pytest.raises(ValueError, match="base_url"):
        load_config(write_yaml(tmp_path, text))


def test_invalid_placement_rejected(tmp_path):
    text = MINIMAL.replace("placement: local", "placement: moon")
    with pytest.raises(ValueError, match="placement"):
        load_config(write_yaml(tmp_path, text))


def test_repo_config_q4_loads():
    cfg = load_config(REPO_ROOT / "configs" / "local-llamacpp-q4.yaml")
    assert cfg.extra_body["chat_template_kwargs"] == {"enable_thinking": False}
    assert cfg.extra_body["cache_prompt"] is False


LOCAL_CONFIGS = {
    "local-llamacpp-q4": "configs/local-llamacpp-q4.yaml",
    "local-llamacpp-q8": "configs/local-llamacpp-q8.yaml",
    "local-llamacpp-bf16": "configs/local-llamacpp-bf16.yaml",
    "local-ollama-q4": "configs/local-ollama-q4.yaml",
}


def test_shipped_local_configs_load_with_expected_ids_and_distinct_ports():
    cfgs = {name: load_config(REPO_ROOT / rel) for name, rel in LOCAL_CONFIGS.items()}
    assert {name: cfg.id for name, cfg in cfgs.items()} == {name: name for name in LOCAL_CONFIGS}
    assert all(cfg.placement == "local" for cfg in cfgs.values())
    ports = [urlparse(cfg.base_url).port for cfg in cfgs.values()]
    assert len(set(ports)) == len(ports)
    health_ports = [urlparse(cfg.health_url).port for cfg in cfgs.values()]
    assert health_ports == ports


def _without_flag(argv: list[str], flag: str) -> list[str]:
    """argv with ``flag`` and its value removed."""
    out, skip = [], False
    for arg in argv:
        if skip:
            skip = False
        elif arg == flag:
            skip = True
        else:
            out.append(arg)
    return out


def test_llamacpp_configs_differ_only_in_model_and_port():
    cfgs = [load_config(REPO_ROOT / rel) for name, rel in LOCAL_CONFIGS.items() if name.startswith("local-llamacpp")]
    assert len(cfgs) == 3
    for cfg in cfgs:
        assert cfg.launch[cfg.launch.index("-m") + 1] == cfg.model_file
        port = str(urlparse(cfg.base_url).port)
        assert cfg.launch[cfg.launch.index("--port") + 1] == port
    flags = [_without_flag(_without_flag(cfg.launch, "-m"), "--port") for cfg in cfgs]
    assert flags[0] == flags[1] == flags[2]
    assert cfgs[0].extra_body == cfgs[1].extra_body == cfgs[2].extra_body
    assert cfgs[0].perf_extra_body == cfgs[1].perf_extra_body == cfgs[2].perf_extra_body
    assert cfgs[0].version_cmd == cfgs[1].version_cmd == cfgs[2].version_cmd

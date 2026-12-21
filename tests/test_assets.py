import hashlib
import io
import zipfile
from pathlib import Path

import httpx
import pytest

from llmbench.assets import Asset, check, fetch, load_manifest

REPO = Path(__file__).resolve().parents[1]


def make_asset(payload: bytes, **kw) -> Asset:
    base = dict(name="a", url="https://example.test/files/model.gguf",
                sha256=hashlib.sha256(payload).hexdigest(), size=len(payload),
                licence="MIT", dest="models")
    base.update(kw)
    return Asset(**base)


def client_serving(payload: bytes, calls: list | None = None) -> httpx.Client:
    def handler(request):
        if calls is not None:
            calls.append(str(request.url))
        return httpx.Response(200, content=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_repository_manifest_is_valid():
    assets = load_manifest(REPO / "models" / "manifest.toml")
    names = {a.name for a in assets}
    assert {"llama-cpp-cuda-win", "llama-3.1-8b-instruct-q4_k_m", "llama-3.1-8b-instruct-q8_0"} <= names
    for a in assets:
        assert a.url.startswith("https://") and a.size > 0 and a.licence
        # Sources are pinned: a release tag or a commit, never a moving "main".
        assert "/resolve/main/" not in a.url and "/latest/" not in a.url


def test_fetch_downloads_verifies_and_skips_when_present(tmp_path: Path):
    payload = b"weights" * 1000
    asset = make_asset(payload)
    calls: list = []
    assert fetch(asset, tmp_path, client=client_serving(payload, calls), log=lambda s: None) == "downloaded"
    assert (tmp_path / "models" / "model.gguf").read_bytes() == payload
    assert not list((tmp_path / "downloads").glob("*.part"))
    assert check(asset, tmp_path) == "ok"
    assert fetch(asset, tmp_path, client=client_serving(payload, calls), log=lambda s: None) == "present"
    assert len(calls) == 1


def test_fetch_rejects_a_wrong_file_and_leaves_nothing(tmp_path: Path):
    asset = make_asset(b"expected bytes")
    with pytest.raises(ValueError, match="verification failed"):
        fetch(asset, tmp_path, client=client_serving(b"something else!"), log=lambda s: None)
    assert check(asset, tmp_path) == "missing"
    assert not list((tmp_path / "downloads").glob("*.part"))


def test_check_detects_a_changed_file(tmp_path: Path):
    payload = b"abc" * 10
    asset = make_asset(payload)
    fetch(asset, tmp_path, client=client_serving(payload), log=lambda s: None)
    (tmp_path / "models" / "model.gguf").write_bytes(b"x" * len(payload))
    assert check(asset, tmp_path) == "mismatch"


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_zip_assets_are_kept_and_unpacked(tmp_path: Path):
    payload = zip_bytes({"llama-server.exe": b"MZ", "ggml.dll": b"dll"})
    asset = make_asset(payload, url="https://example.test/b1/llama.zip", dest="bin", unzip=True)
    fetch(asset, tmp_path, client=client_serving(payload), log=lambda s: None)
    assert (tmp_path / "downloads" / "llama.zip").exists()
    assert (tmp_path / "bin" / "llama-server.exe").read_bytes() == b"MZ"
    assert check(asset, tmp_path) == "ok"


def test_zip_entries_cannot_escape_dest(tmp_path: Path):
    payload = zip_bytes({"../evil.txt": b"x"})
    asset = make_asset(payload, url="https://example.test/b1/bad.zip", dest="bin", unzip=True)
    with pytest.raises(ValueError, match="escapes"):
        fetch(asset, tmp_path, client=client_serving(payload), log=lambda s: None)
    assert not (tmp_path / "evil.txt").exists()


@pytest.mark.parametrize("entry,msg", [
    ('name="a"\nurl="u"\nsha256="XYZ"\nsize=1\nlicence="l"\ndest="models"\n', "sha256"),
    (f'name="a"\nurl="u"\nsha256="{"0" * 64}"\nsize=1\nlicence="l"\ndest="../x"\n', "inside"),
    (f'name="a"\nurl="u"\nsha256="{"0" * 64}"\nsize=1\nlicence="l"\ndest="m"\nmirror="x"\n', "unknown"),
])
def test_manifest_rejects_bad_entries(tmp_path: Path, entry: str, msg: str):
    p = tmp_path / "m.toml"
    p.write_text("[[asset]]\n" + entry, encoding="utf-8")
    with pytest.raises(ValueError, match=msg):
        load_manifest(p)

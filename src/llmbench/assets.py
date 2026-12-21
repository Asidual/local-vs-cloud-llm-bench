"""Downloads listed in ``models/manifest.toml``, checked by sha256.

Every model, binary or dataset the benchmark uses is an entry of the manifest: source URL
(pinned to a release tag or a commit), size, sha256, licence and where it goes. Nothing is
downloaded any other way, so another machine gets byte-identical files from the docs alone.

Files land in ``downloads/<file>.part`` first and are moved into place only once their
sha256 matches; zip archives stay in ``downloads/`` (so ``--check`` can verify them) and
are unpacked into their ``dest`` folder.
"""

from __future__ import annotations

import hashlib
import shutil
import tomllib
import zipfile
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Callable

import httpx

CHUNK = 1 << 20


@dataclass
class Asset:
    name: str
    url: str
    sha256: str
    size: int
    licence: str
    dest: str
    unzip: bool = False
    file: str = ""
    notes: str = ""

    @property
    def filename(self) -> str:
        return self.file or self.url.rsplit("/", 1)[-1].split("?", 1)[0]

    def stored_path(self, root: Path) -> Path:
        """Where the verified file is kept: the archive in downloads/, or the file in dest."""
        return root / ("downloads" if self.unzip else self.dest) / self.filename


def load_manifest(path: Path) -> list[Asset]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Asset)}
    assets = []
    for i, entry in enumerate(data.get("asset", [])):
        unknown = set(entry) - known
        if unknown:
            raise ValueError(f"{path}: asset #{i + 1} has unknown keys {sorted(unknown)}")
        a = Asset(**entry)
        if len(a.sha256) != 64 or any(c not in "0123456789abcdef" for c in a.sha256):
            raise ValueError(f"{path}: asset {a.name!r} needs a lower-case hex sha256")
        if Path(a.dest).is_absolute() or ".." in Path(a.dest).parts:
            raise ValueError(f"{path}: asset {a.name!r} dest must stay inside the repository")
        assets.append(a)
    names = [a.name for a in assets]
    if len(set(names)) != len(names):
        raise ValueError(f"{path}: duplicate asset names")
    return assets


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def check(asset: Asset, root: Path) -> str:
    """'ok', 'missing' or 'mismatch' for the stored file."""
    p = asset.stored_path(root)
    if not p.exists():
        return "missing"
    if p.stat().st_size != asset.size or sha256_of(p) != asset.sha256:
        return "mismatch"
    return "ok"


def _unpack(asset: Asset, root: Path, archive: Path) -> None:
    dest = root / asset.dest
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(archive) as zf:
        members = zf.infolist()
        for m in members:
            target = (dest / m.filename).resolve()
            if dest_resolved not in target.parents:
                raise ValueError(f"archive entry escapes {dest}: {m.filename}")
        if all((dest / m.filename).exists() for m in members):
            return
        zf.extractall(dest)


def fetch(
    asset: Asset,
    root: Path,
    *,
    client: httpx.Client | None = None,
    log: Callable[[str], None] = print,
) -> str:
    """Download (if needed), verify, unpack. Returns 'present' or 'downloaded'."""
    stored = asset.stored_path(root)
    if check(asset, root) == "ok":
        if asset.unzip:
            _unpack(asset, root, stored)
        return "present"

    part = root / "downloads" / f"{asset.filename}.part"
    part.parent.mkdir(parents=True, exist_ok=True)
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=httpx.Timeout(60, read=300))
    try:
        log(f"[{asset.name}] downloading {asset.size / 2**20:,.0f} MiB from {asset.url}")
        h = hashlib.sha256()
        n = 0
        with client.stream("GET", asset.url) as resp:
            resp.raise_for_status()
            with part.open("wb") as f:
                for chunk in resp.iter_bytes(CHUNK):
                    f.write(chunk)
                    h.update(chunk)
                    n += len(chunk)
    finally:
        if own:
            client.close()

    if n != asset.size or h.hexdigest() != asset.sha256:
        part.unlink(missing_ok=True)
        raise ValueError(
            f"[{asset.name}] verification failed: got {n} bytes, sha256 {h.hexdigest()}; "
            f"expected {asset.size} bytes, sha256 {asset.sha256}"
        )
    stored.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(part), stored)
    if asset.unzip:
        _unpack(asset, root, stored)
    log(f"[{asset.name}] verified and stored in {stored.parent}")
    return "downloaded"

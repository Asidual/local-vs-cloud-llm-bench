"""Engine lifecycle: launch a local inference server, wait until healthy, tear down its whole process tree."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
import psutil

from bench.config import BackendConfig

HEALTH_TIMEOUT_S = 300.0
HEALTH_POLL_S = 1.0
HEALTH_REQUEST_TIMEOUT_S = 5.0
KILL_WAIT_S = 10.0
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class EngineStartError(RuntimeError):
    """The engine did not become healthy (crashed, timed out, or its port was already taken)."""


class EngineCrashedError(RuntimeError):
    """The launched engine process exited while the run was in progress."""


def normalize_argv(argv: list[str]) -> list[str]:
    """On Windows, normalise a relative ``dir/tool.exe`` argv[0]: CreateProcess rejects forward slashes there.

    Relative paths resolve against the current working directory, so ``bench run`` is run from the repo root.
    """
    if os.name == "nt" and argv and "/" in argv[0]:
        return [os.path.normpath(argv[0]), *argv[1:]]
    return list(argv)


def is_loopback(url: str) -> bool:
    """True for 127.0.0.1 / localhost / ::1 URLs (HTTP clients then ignore proxy env vars)."""
    return urlparse(url).hostname in LOOPBACK_HOSTS


def kill_process_tree(pid: int, timeout: float = KILL_WAIT_S) -> None:
    """Kill a process and all of its descendants, children first, and wait for them to exit.

    Descendants are listed while the root is still alive: once it is gone, Windows children (e.g. the
    runners spawned by ``ollama serve``) can no longer be found through it.
    """
    try:
        root = psutil.Process(pid)
        procs = root.children(recursive=True)
    except psutil.NoSuchProcess:
        return
    for proc in reversed(procs):  # deepest first
        try:
            proc.kill()
        except psutil.NoSuchProcess:
            pass
    try:  # children spawned between the listing and the kills
        late = [p for p in root.children(recursive=True) if p not in procs]
    except psutil.NoSuchProcess:
        late = []
    for proc in late:
        try:
            proc.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        root.kill()
    except psutil.NoSuchProcess:
        pass
    psutil.wait_procs([*procs, *late, root], timeout=timeout)


def kill_known_processes(known: dict[int, float], timeout: float = KILL_WAIT_S) -> None:
    """Kill every process in ``{pid: create_time}`` that still exists with the same create time.

    Catches descendants orphaned when the engine root exited by itself: they can no longer be reached
    through the root, and the create time guards against killing an unrelated process that reused the pid.
    """
    procs = []
    for pid, created in known.items():
        try:
            proc = psutil.Process(pid)
            if proc.create_time() == created:
                procs.append(proc)
        except psutil.NoSuchProcess:
            continue
    for proc in procs:
        try:
            proc.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=timeout)


class Engine:
    """Context manager around one inference server.

    With ``cfg.launch``: start the process (env = os.environ + ``launch_env``, stdout and stderr to
    ``log_path``), poll ``cfg.health_url`` every second until it returns HTTP 200, and on exit kill the
    whole process tree, including descendants orphaned by a root that exited on its own (their pids are
    snapshotted when the engine becomes healthy and at every ``check_alive``). Fails fast if something
    already answers at ``health_url`` before launch (it would be measured instead of our engine) or if
    the process exits early. ``check_alive`` raises ``EngineCrashedError`` once the process has exited.
    Without ``launch`` it only checks ``health_url`` once, when one is configured.
    """

    def __init__(self, cfg: BackendConfig, log_path: Path):
        self.cfg = cfg
        self.log_path = Path(log_path)
        self._proc: subprocess.Popen | None = None
        self._log = None
        self._known: dict[int, float] = {}  # descendant pid -> create_time

    @property
    def pid(self) -> int | None:
        return self._proc.pid if self._proc is not None else None

    def check_alive(self) -> None:
        """Raise ``EngineCrashedError`` if the launched engine has exited; no-op when nothing was launched."""
        if self._proc is None:
            return
        self._snapshot_descendants()
        code = self._proc.poll()
        if code is not None:
            raise EngineCrashedError(
                f"{self.cfg.id}: engine exited with code {code} during the run; see {self.log_path}"
            )

    def _snapshot_descendants(self) -> None:
        try:
            children = psutil.Process(self._proc.pid).children(recursive=True)
        except psutil.NoSuchProcess:
            return
        for child in children:
            try:
                self._known[child.pid] = child.create_time()
            except psutil.NoSuchProcess:
                continue

    def _health_ok(self, client: httpx.Client) -> bool:
        try:
            return client.get(self.cfg.health_url).status_code == 200
        except httpx.HTTPError:
            return False

    def __enter__(self) -> Engine:
        cfg = self.cfg
        if not cfg.health_url:
            if cfg.launch:
                raise EngineStartError(f"{cfg.id}: 'launch' requires 'health_url'")
            return self
        with httpx.Client(timeout=HEALTH_REQUEST_TIMEOUT_S, trust_env=not is_loopback(cfg.health_url)) as client:
            if not cfg.launch:
                if not self._health_ok(client):
                    raise EngineStartError(f"{cfg.id}: {cfg.health_url} is not healthy")
                return self
            if self._health_ok(client):
                raise EngineStartError(
                    f"{cfg.id}: something already answers at {cfg.health_url}; stop it before launching"
                )
            self._launch()
            try:
                self._wait_healthy(client)
                self._snapshot_descendants()
            except BaseException:
                self._teardown()
                raise
        return self

    def _launch(self) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = self.log_path.open("ab")
        try:
            self._proc = subprocess.Popen(
                normalize_argv(self.cfg.launch),
                env={**os.environ, **self.cfg.launch_env},
                stdin=subprocess.DEVNULL,
                stdout=self._log,
                stderr=subprocess.STDOUT,
            )
        except OSError as exc:
            self._log.close()
            self._log = None
            raise EngineStartError(f"{self.cfg.id}: cannot launch {self.cfg.launch[0]!r}: {exc}") from exc

    def _wait_healthy(self, client: httpx.Client) -> None:
        deadline = time.monotonic() + HEALTH_TIMEOUT_S
        while True:
            code = self._proc.poll()
            if code is not None:
                raise EngineStartError(
                    f"{self.cfg.id}: engine exited with code {code} before becoming healthy; see {self.log_path}"
                )
            if self._health_ok(client):
                return
            if time.monotonic() >= deadline:
                raise EngineStartError(
                    f"{self.cfg.id}: {self.cfg.health_url} not healthy after {HEALTH_TIMEOUT_S:.0f} s; "
                    f"see {self.log_path}"
                )
            time.sleep(HEALTH_POLL_S)

    def _teardown(self) -> None:
        if self._proc is not None:
            if self._proc.poll() is None:  # an exited root's pid may already belong to someone else
                self._snapshot_descendants()
                kill_process_tree(self._proc.pid)
            kill_known_processes(self._known)
            try:
                self._proc.wait(timeout=KILL_WAIT_S)
            except subprocess.TimeoutExpired:
                pass
        if self._log is not None:
            self._log.close()
            self._log = None

    def __exit__(self, *exc) -> None:
        self._teardown()

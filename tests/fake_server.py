"""Fake OpenAI-compatible streaming server for runner/engine tests (stdlib only).

Usage: python tests/fake_server.py --port 8123 [--tokens 8] [--delay 0.001] [--reasoning]
       [--fail-start] [--die-after N] [--pid-file path] [--spawn-child]

- ``GET /health``: 200 when ready; 503 forever with ``--fail-start`` (the process stays alive, so the
  caller must time out and kill it).
- ``POST /v1/chat/completions``: SSE stream of ``min(--tokens, max_tokens)`` content chunks (one token
  each, ``--delay`` seconds apart), a usage chunk and ``[DONE]``, over HTTP/1.1 chunked encoding so
  connections are kept alive. ``--reasoning`` first emits a ``reasoning_content`` delta (a thinking leak).
- ``--die-after N``: the process exits (code 1) right after finishing its N-th chat completion, like an
  engine crashing mid-run; requests still in flight are cut.
- ``--pid-file`` writes this process's pid (and the child's, with ``--spawn-child``, which starts a
  sleeping grandchild like ``ollama serve`` starts runners) one per line.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--tokens", type=int, default=8)
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--reasoning", action="store_true")
    parser.add_argument("--fail-start", action="store_true")
    parser.add_argument("--die-after", type=int)
    parser.add_argument("--pid-file")
    parser.add_argument("--spawn-child", action="store_true")
    return parser.parse_args(argv)


def make_handler(args: argparse.Namespace) -> type[BaseHTTPRequestHandler]:
    served = 0
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *a):  # noqa: A002 - keep engine.log quiet
            pass

        def _send_json(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _chunk(self, payload: str) -> None:
            data = f"data: {payload}\n\n".encode()
            self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n")
            self.wfile.flush()

        def do_GET(self) -> None:
            if self.path == "/health":
                if args.fail_start:
                    self._send_json(503, {"error": "loading model"})
                else:
                    self._send_json(200, {"status": "ok"})
            else:
                self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": "not found"})
                return
            n_tokens = min(args.tokens, int(body.get("max_tokens") or args.tokens))
            prompt_chars = sum(len(m.get("content", "")) for m in body.get("messages", []))

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            if args.reasoning:
                self._chunk(json.dumps({"choices": [{"index": 0, "delta": {"reasoning_content": "Let me think."}}]}))
            for i in range(n_tokens):
                if args.delay:
                    time.sleep(args.delay)
                finish = "length" if i == n_tokens - 1 else None
                delta = {"content": "yes" if i == 0 else " tok"}
                self._chunk(json.dumps({"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}))
            usage = {"prompt_tokens": prompt_chars // 4, "completion_tokens": n_tokens}
            self._chunk(json.dumps({"choices": [], "usage": usage}))
            self._chunk("[DONE]")
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            if args.die_after is not None:
                nonlocal served
                with lock:
                    served += 1
                    if served >= args.die_after:
                        os._exit(1)

    return Handler


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    pids = [os.getpid()]
    if args.spawn_child:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        pids.append(child.pid)
    if args.pid_file:
        with open(args.pid_file, "w", encoding="utf-8") as handle:
            handle.write("\n".join(str(p) for p in pids) + "\n")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(args))
    server.daemon_threads = True
    server.serve_forever()


if __name__ == "__main__":
    main()

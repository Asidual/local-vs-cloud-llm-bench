"""Command line: ``llmbench fetch``, ``check``, ``run``, ``report``, ``capacity``, ``charts``."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import httpx

from llmbench.assets import check, fetch, load_manifest
from llmbench.capacity import load_slo, render_capacity
from llmbench.charts import build_charts
from llmbench.config import Target, load_targets
from llmbench.prompts import default_prompts
from llmbench.report import load_runs, render, render_by_prompt_size
from llmbench.runner import BenchParams, build_run_file, now_utc, run_target, write_run_file

REPO = Path(__file__).resolve().parents[2]
DEFAULT_SWEEP = [1, 2, 4, 8, 12, 16, 24, 32]


def _select(targets: list[Target], names: list[str] | None) -> list[Target]:
    if not names:
        return targets
    by_name = {t.name: t for t in targets}
    missing = [n for n in names if n not in by_name]
    if missing:
        raise SystemExit(f"unknown target(s): {', '.join(missing)}; known: {', '.join(by_name)}")
    return [by_name[n] for n in names]


def _int_list(s: str) -> list[int]:
    try:
        vals = [int(x) for x in s.split(",") if x.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected comma-separated integers, got {s!r}")
    if not vals or any(v < 1 for v in vals):
        raise argparse.ArgumentTypeError("concurrency levels must be positive integers")
    return vals


def cmd_check(args: argparse.Namespace) -> int:
    targets = _select(load_targets(args.targets), args.target)
    bad = 0
    for t in targets:
        try:
            r = httpx.get(f"{t.base_url.rstrip('/')}/models", headers=t.headers(), timeout=5)
            ids = [m.get("id") for m in r.json().get("data", [])] if r.status_code == 200 else []
            status = "ok" if r.status_code == 200 else f"HTTP {r.status_code}"
            listed = ("listed" if t.model in ids
                      else f"not listed (server has: {', '.join(map(str, ids[:5])) or 'none'})")
            print(f"{t.name}: {status}, model {t.model!r} {listed}")
            if r.status_code != 200:
                bad += 1
        except (httpx.HTTPError, RuntimeError, ValueError) as exc:
            bad += 1
            print(f"{t.name}: unreachable ({exc})")
    return 1 if bad else 0


def cmd_run(args: argparse.Namespace) -> int:
    targets = _select(load_targets(args.targets), args.target)
    params = BenchParams(
        concurrency=args.concurrency,
        requests_min=args.requests_min,
        requests_per_slot=args.requests_per_slot,
        max_tokens=args.max_tokens,
        warmup=args.warmup,
        repeats=args.repeats,
        arrival=args.arrival,
        ramp_s=args.ramp_s,
    )
    prompts = default_prompts()
    for t in targets:
        # Repeat-major: the whole sweep, then the whole sweep again, so slow drift
        # (thermals) spreads over every level instead of landing on the last one.
        for r in range(1, params.repeats + 1):
            if params.repeats > 1:
                print(f"[{t.name}] repeat {r} of {params.repeats}")
            started = now_utc()
            body = asyncio.run(run_target(t, prompts, params))
            run = build_run_file(t, prompts, params, body, started, REPO, repeat=r)
            path = write_run_file(run, Path(args.out))
            print(f"[{t.name}] written {path}")
    return 0


def _load(run_paths: list[str]) -> list[dict]:
    paths = [Path(p) for p in run_paths]
    missing = [p for p in paths if not p.exists()]
    if missing:
        raise SystemExit(f"not found: {', '.join(map(str, missing))}")
    return load_runs(paths)


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"written {out}")
    else:
        sys.stdout.write(text)


def cmd_report(args: argparse.Namespace) -> int:
    runs = _load(args.runs)
    text = render(runs)
    if args.by_prompt_size:
        text += "\n" + render_by_prompt_size(runs)
    _emit(text, args.out)
    return 0


def cmd_capacity(args: argparse.Namespace) -> int:
    _emit(render_capacity(_load(args.runs), load_slo(Path(args.slo))), args.out)
    return 0


def cmd_charts(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, svg in build_charts(_load(args.runs), load_slo(Path(args.slo))).items():
        (out / name).write_text(svg, encoding="utf-8")
        print(f"written {out / name}")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    assets = load_manifest(Path(args.manifest))
    if args.only:
        known = {a.name for a in assets}
        missing = [n for n in args.only if n not in known]
        if missing:
            raise SystemExit(f"unknown asset(s): {', '.join(missing)}; known: {', '.join(sorted(known))}")
        assets = [a for a in assets if a.name in args.only]
    bad = 0
    for a in assets:
        if args.check:
            state = check(a, REPO)
            bad += state != "ok"
            print(f"{a.name}: {state} ({a.stored_path(REPO).relative_to(REPO)})")
        else:
            print(f"{a.name}: {fetch(a, REPO)}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="llmbench", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_targets(p: argparse.ArgumentParser) -> None:
        p.add_argument("--targets", default="targets.toml", help="targets file (default: targets.toml)")
        p.add_argument("--target", action="append", help="only this target (repeatable)")

    p = sub.add_parser("check", help="check that each target answers and serves its model")
    add_targets(p)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("run", help="measure the targets and write one run file each")
    add_targets(p)
    p.add_argument("--concurrency", type=_int_list, default=DEFAULT_SWEEP,
                   help="comma-separated levels (default: %(default)s)")
    p.add_argument("--requests-min", type=int, default=16, help="requests per level, at least")
    p.add_argument("--requests-per-slot", type=int, default=4,
                   help="requests per level = max(min, this x concurrency)")
    p.add_argument("--max-tokens", type=int, default=256)
    p.add_argument("--warmup", type=int, default=2)
    p.add_argument("--repeats", type=int, default=1, help="run the whole sweep this many times")
    p.add_argument("--arrival", choices=["ramp", "burst"], default="ramp",
                   help="users start spread over --ramp-s (default) or all at once")
    p.add_argument("--ramp-s", type=float, default=5.0,
                   help="seconds over which a level's users start (default: %(default)s)")
    p.add_argument("--out", default="results/raw")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("fetch", help="download the assets of models/manifest.toml, sha256-checked")
    p.add_argument("--manifest", default=str(REPO / "models" / "manifest.toml"))
    p.add_argument("--only", action="append", help="only this asset (repeatable)")
    p.add_argument("--check", action="store_true", help="verify the files on disk, download nothing")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("report", help="Markdown table from run files")
    p.add_argument("runs", nargs="+")
    p.add_argument("--out")
    p.add_argument("--by-prompt-size", action="store_true",
                   help="also split TTFT by prompt size (prefill or queueing?)")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("capacity", help="pass / fail per level against the SLO, capacity per setup")
    p.add_argument("runs", nargs="+")
    p.add_argument("--slo", default=str(REPO / "slo.toml"))
    p.add_argument("--out")
    p.set_defaults(func=cmd_capacity)

    p = sub.add_parser("charts", help="SVG charts against concurrency, with the SLO lines")
    p.add_argument("runs", nargs="+")
    p.add_argument("--slo", default=str(REPO / "slo.toml"))
    p.add_argument("--out", required=True, help="folder for the SVG files")
    p.set_defaults(func=cmd_charts)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

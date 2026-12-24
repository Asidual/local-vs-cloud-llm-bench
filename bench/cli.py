"""Command-line entry point: `bench <subcommand>`. Run it from the repo root (paths in configs are relative)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bench.dataset import REVISION, fetch_dataset, load_items, sample_ids
from bench.engine import EngineCrashedError, EngineStartError
from bench.runner import EVAL_DIR, PERF_IDS, PHASES, QUALITY_IDS, ReasoningLeakError, RunAbortedError, run_config


def cmd_fetch_data(args: argparse.Namespace) -> int:
    parquet = fetch_dataset(Path(args.data_dir))
    items = load_items(parquet)
    quality, perf = sample_ids(items)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    for path, ids in ((QUALITY_IDS, quality), (PERF_IDS, perf)):
        path.write_text("\n".join(ids) + "\n", encoding="utf-8", newline="\n")
    print(f"revision {REVISION}: {len(items)} items; wrote {len(quality)} quality and {len(perf)} perf IDs")
    return 0


def _phases(value: str) -> set[str]:
    phases = {p.strip() for p in value.split(",") if p.strip()}
    if not phases or not phases <= set(PHASES):
        raise argparse.ArgumentTypeError(f"expected a comma-separated subset of {','.join(PHASES)}, got {value!r}")
    return phases


def _positive_int(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be >= 1, got {n}")
    return n


def cmd_run(args: argparse.Namespace) -> int:
    try:
        run_dir = run_config(Path(args.config), out_root=Path(args.out), phases=args.phases, limit=args.limit)
    except (EngineStartError, EngineCrashedError, ReasoningLeakError, RunAbortedError) as exc:
        print(f"run aborted ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1
    print(f"complete run: {run_dir}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from bench.report import build_report  # written by a later task

    build_report(results_root=Path(args.results), out=Path(args.out), reference_id=args.reference)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bench", description="Local vs cloud LLM benchmark harness")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch-data", help="download the pinned HotpotQA file and write the sampled ID lists")
    fetch.add_argument("--data-dir", default="data", help="where to store the parquet (default: data)")
    fetch.set_defaults(func=cmd_fetch_data)

    run = sub.add_parser("run", help="run one backend config (from the repo root; writes results/<run-id>/)")
    run.add_argument("config", help="backend config YAML, e.g. configs/local-llamacpp-q4.yaml")
    run.add_argument(
        "--phases", type=_phases, default=set(PHASES), help="comma-separated: quality,perf (default: both)"
    )
    run.add_argument(
        "--limit", type=_positive_int, help="smoke runs only: truncate quality items and perf windows to N"
    )
    run.add_argument("--out", default="results", help="results root (default: results)")
    run.set_defaults(func=cmd_run)

    report = sub.add_parser("report", help="build tables and charts from the latest complete runs")
    report.add_argument("--results", default="results", help="results root (default: results)")
    report.add_argument("--out", default="reports", help="output directory (default: reports)")
    report.add_argument("--reference", default="local-llamacpp-bf16", help="reference config id for quality diffs")
    report.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

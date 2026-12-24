"""Run one backend config end to end: engine up, quality phase, perf sweep, memory, metadata, summary.

Run directory ``<out_root>/<config id>__<UTC start>/``: ``meta.json``, ``engine.log``, ``quality.jsonl``,
``quality_summary.json``, ``perf.jsonl``, ``perf_summary.json``, ``memory.json`` and, written last,
``summary.json``. A run directory without ``summary.json`` is incomplete by definition (aborted or crashed)
and must not be reported. Relative paths (configs, ``launch``, data) resolve against the current working
directory, so runs are started from the repo root.
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx

from bench import dataset
from bench.client import RequestRecord, has_reasoning_leak, stream_chat
from bench.config import BackendConfig, load_config
from bench.dataset import Item, new_request_uid, perf_messages, qa_messages
from bench.engine import Engine, is_loopback, normalize_argv
from bench.loadgen import run_level, warmup_and_window
from bench.memory import make_sampler
from bench.meta import collect_meta
from bench.metrics import aggregate_reps, summarize_level
from bench.scoring import bootstrap_ci, clean_prediction, exact_match, f1_score

EVAL_DIR = Path("configs/eval")
QUALITY_IDS = EVAL_DIR / "hotpotqa_quality_ids.txt"
PERF_IDS = EVAL_DIR / "hotpotqa_perf_ids.txt"
DATA_PARQUET = Path("data") / dataset.FILENAME

PHASES = ("quality", "perf")
QUALITY_MAX_TOKENS = 64
PERF_MAX_TOKENS = 256
MAX_LEAK_RATE = 0.01
MAX_ERROR_RATE = 0.5  # abort threshold; the > 1% error_flag of summarize_level stays a flag
HEADLINE_PERF_KEYS = ("ttft_p95", "tpot_p95", "output_tok_per_s", "error_rate")  # medians over reps


class ReasoningLeakError(RuntimeError):
    """More than 1% of a phase's requests carried reasoning although thinking was supposed to be off."""


class RunAbortedError(RuntimeError):
    """A phase or repetition had so many failed requests (>= 50%) that its numbers would be meaningless."""


def score_quality(records: list[RequestRecord], items: dict[str, Item]) -> dict[str, dict]:
    """``{item_id: {"em", "f1", "prediction"}}``; an errored request scores 0 with an empty prediction."""
    per_item: dict[str, dict] = {}
    for r in records:
        if r.error:
            per_item[r.item_id] = {"em": 0.0, "f1": 0.0, "prediction": ""}
            continue
        pred = clean_prediction(r.content)
        gold = items[r.item_id].answer
        per_item[r.item_id] = {"em": exact_match(pred, gold), "f1": f1_score(pred, gold), "prediction": pred}
    return per_item


def load_eval_data() -> tuple[dict[str, Item], list[str], list[str]]:
    """(items by id, quality ids, perf ids) from the pinned parquet and the committed ID lists."""
    items = dataset.load_items(DATA_PARQUET)
    quality = QUALITY_IDS.read_text(encoding="utf-8").split()
    perf = PERF_IDS.read_text(encoding="utf-8").split()
    missing = [i for i in (*quality, *perf) if i not in items]
    if missing:
        raise ValueError(f"{len(missing)} eval IDs not in {DATA_PARQUET}, e.g. {missing[0]}")
    return items, quality, perf


def _utc_iso(ts: datetime) -> str:
    return ts.isoformat(timespec="seconds").replace("+00:00", "Z")


def _write_json(path: Path, data: dict) -> None:
    """Write via a temp file and rename, so a file that exists is always complete."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _append_jsonl(path: Path, records: list[RequestRecord], **fields) -> None:
    with path.open("a", encoding="utf-8") as handle:
        for r in records:
            handle.write(json.dumps({**r.to_json(), **fields}) + "\n")


def _check_leaks(phase: str, leaks: int, n: int) -> None:
    if n and leaks / n > MAX_LEAK_RATE:
        raise ReasoningLeakError(
            f"{phase}: {leaks}/{n} requests carried reasoning (> {MAX_LEAK_RATE:.0%}); "
            "thinking is not disabled on this backend, results would not be comparable"
        )


def _check_errors(phase: str, errors: int, n: int) -> None:
    if n and errors / n >= MAX_ERROR_RATE:
        raise RunAbortedError(
            f"{phase}: {errors}/{n} requests failed (>= {MAX_ERROR_RATE:.0%}); "
            "the backend is down or unreachable, see the error fields in the .jsonl"
        )


def _ci(values: list[float]) -> dict:
    mean, low, high = bootstrap_ci(values)
    return {"mean": mean, "ci_low": low, "ci_high": high}


async def _quality_phase(
    client: httpx.AsyncClient,
    cfg: BackendConfig,
    items: dict[str, Item],
    ids: list[str],
    run_dir: Path,
    engine: Engine,
) -> dict:
    workers = cfg.quality_concurrency

    async def send(index: int, warmup: bool) -> RequestRecord:
        item = items[ids[index]]
        record = RequestRecord(
            request_uid=new_request_uid(), item_id=item.id, phase="quality", concurrency=workers,
            repetition=0, index=index, warmup=warmup,
        )
        return await stream_chat(client, cfg, qa_messages(item), QUALITY_MAX_TOKENS, {}, record)

    records = await run_level(send, workers, 0, len(ids))
    _append_jsonl(run_dir / "quality.jsonl", records)

    engine.check_alive()  # a crash mid-phase would otherwise score as wrong answers
    errors = sum(1 for r in records if r.error)
    _check_errors("quality", errors, len(records))
    leaks = sum(1 for r in records if has_reasoning_leak(r))
    _check_leaks("quality", leaks, len(records))

    per_item = score_quality(records, items)
    summary = {
        "n": len(records),
        "max_tokens": QUALITY_MAX_TOKENS,
        "concurrency": workers,
        "em": _ci([v["em"] for v in per_item.values()]),
        "f1": _ci([v["f1"] for v in per_item.values()]),
        "errors": errors,
        "reasoning_leak_count": leaks,
        "usage_missing_count": sum(1 for r in records if r.usage_missing),
        "per_item": per_item,
    }
    _write_json(run_dir / "quality_summary.json", summary)
    return summary


async def _perf_phase(
    client: httpx.AsyncClient,
    cfg: BackendConfig,
    items: dict[str, Item],
    ids: list[str],
    run_dir: Path,
    engine: Engine,
    memory: dict,
    limit: int | None,
) -> dict:
    perf_summary: dict[str, dict] = {}
    cursor = 0  # perf items cycle over the pool across the whole sweep

    for n in cfg.concurrency:
        n_warmup, window = warmup_and_window(n)
        n_measured = min(window, limit) if limit else window
        sampler = make_sampler(cfg.memory_sampler)
        if engine.pid is not None:
            sampler.set_pid(engine.pid)
        await asyncio.to_thread(sampler.start)  # blocks for the sampler's baseline window
        reps: list[dict] = []
        try:
            for rep in range(cfg.repetitions):
                offset = cursor

                async def send(index: int, warmup: bool, rep: int = rep, offset: int = offset) -> RequestRecord:
                    item = items[ids[(offset + index) % len(ids)]]
                    uid = new_request_uid()
                    record = RequestRecord(
                        request_uid=uid, item_id=item.id, phase="perf", concurrency=n,
                        repetition=rep, index=index, warmup=warmup,
                    )
                    return await stream_chat(
                        client, cfg, perf_messages(item, uid), PERF_MAX_TOKENS, cfg.perf_extra_body, record
                    )

                print(f"perf c={n} rep {rep + 1}/{cfg.repetitions}: {n_warmup} warm-up + {n_measured} measured",
                      flush=True)
                records = await run_level(send, n, n_warmup, n_measured)
                cursor += n_warmup + n_measured
                _append_jsonl(run_dir / "perf.jsonl", records)
                engine.check_alive()
                summary = summarize_level(records)
                _check_errors(f"perf c={n} rep {rep + 1}", summary["errors"], summary["n"])
                _check_leaks(f"perf c={n} rep {rep + 1}", summary["reasoning_leak_count"], summary["n"])
                reps.append(summary)
                print(
                    f"  ttft_p95={_fmt(summary['ttft_p95'])} s  tpot_p95={_fmt(summary['tpot_p95'])} s  "
                    f"out_tok/s={_fmt(summary['output_tok_per_s'])}  errors={summary['errors']}",
                    flush=True,
                )
        finally:
            memory["levels"][str(n)] = sampler.stop()
            _write_json(run_dir / "memory.json", memory)
        perf_summary[str(n)] = {"reps": reps, "aggregate": aggregate_reps(reps)}
        _write_json(run_dir / "perf_summary.json", perf_summary)
    return perf_summary


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4g}"


def _median(aggregate: dict, key: str) -> float | None:
    value = aggregate.get(key)
    return value["median"] if isinstance(value, dict) else None


async def _run_phases(
    cfg: BackendConfig,
    items: dict[str, Item],
    quality_ids: list[str],
    perf_ids: list[str],
    run_dir: Path,
    phases: set[str],
    engine: Engine,
    memory: dict,
    limit: int | None,
) -> tuple[dict | None, dict | None]:
    # One client for the whole run: connections stay alive across requests, phases and levels.
    max_conn = max(max(cfg.concurrency), cfg.quality_concurrency)
    limits = httpx.Limits(max_connections=max_conn, max_keepalive_connections=max_conn)
    async with httpx.AsyncClient(limits=limits, trust_env=not is_loopback(cfg.base_url)) as client:
        quality = perf = None
        if "quality" in phases:
            print(f"quality: {len(quality_ids)} items, {cfg.quality_concurrency} worker(s)", flush=True)
            quality = await _quality_phase(client, cfg, items, quality_ids, run_dir, engine)
            print(f"  EM={quality['em']['mean']:.3f}  F1={quality['f1']['mean']:.3f}  "
                  f"errors={quality['errors']}", flush=True)
        if "perf" in phases:
            print(f"perf: concurrency {cfg.concurrency}, {cfg.repetitions} repetition(s)", flush=True)
            perf = await _perf_phase(client, cfg, items, perf_ids, run_dir, engine, memory, limit)
    return quality, perf


def run_config(
    cfg_path: Path,
    out_root: Path = Path("results"),
    phases: set[str] = frozenset(PHASES),
    limit: int | None = None,
) -> Path:
    """Run the given phases for one backend config; return the run directory.

    ``limit`` (smoke runs only, recorded in meta) truncates the quality item list and each perf window
    (warm-up unchanged). Aborts, with the engine torn down and no ``summary.json``, by raising
    ``EngineStartError`` (never healthy), ``EngineCrashedError`` (the launched engine exited during the run),
    ``RunAbortedError`` (>= 50% of a phase's or repetition's requests failed) or ``ReasoningLeakError``
    (> 1% of requests carried reasoning).
    """
    phases = set(phases)
    if not phases or not phases <= set(PHASES):
        raise ValueError(f"phases must be a non-empty subset of {PHASES}, got {sorted(phases)}")
    if limit is not None and limit < 1:
        raise ValueError(f"limit must be >= 1, got {limit}")
    cfg = load_config(cfg_path)
    items, quality_ids, perf_ids = load_eval_data()
    if limit is not None:
        quality_ids = quality_ids[:limit]

    started = datetime.now(timezone.utc)
    run_id = f"{cfg.id}__{started:%Y%m%d-%H%M%S}"
    run_dir = Path(out_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    print(f"run {run_id} -> {run_dir}", flush=True)

    # Memory counters are adapter-wide: take a baseline before the engine exists.
    sampler = make_sampler(cfg.memory_sampler)
    sampler.start()
    prelaunch = sampler.stop()
    memory = {"prelaunch": {"prelaunch_baseline_mb": prelaunch["baseline_mb"], "sampler": prelaunch}, "levels": {}}
    _write_json(run_dir / "memory.json", memory)

    print(f"engine: starting {cfg.engine}" if cfg.launch else f"engine: {cfg.engine} (not launched)", flush=True)
    with Engine(cfg, run_dir / "engine.log") as engine:
        extra = {
            "run_id": run_id,
            "config_path": str(cfg_path),
            "phases": sorted(phases),
            "limit": limit,
            "launch_argv": normalize_argv(cfg.launch) if cfg.launch else None,
            "launch_env": cfg.launch_env,
            "cwd": os.getcwd(),
        }
        _write_json(run_dir / "meta.json", collect_meta(cfg, extra))
        print("engine: healthy, meta.json written", flush=True)
        quality, perf = asyncio.run(
            _run_phases(cfg, items, quality_ids, perf_ids, run_dir, phases, engine, memory, limit)
        )
        engine.check_alive()  # the engine must have survived the whole run for it to count as complete

    finished = datetime.now(timezone.utc)
    summary = {
        "run_id": run_id,
        "config_id": cfg.id,
        "phases": sorted(phases),
        "limit": limit,
        "started_utc": _utc_iso(started),
        "finished_utc": _utc_iso(finished),
        "headline": {
            "quality_f1_mean": quality["f1"]["mean"] if quality else None,
            "quality_em_mean": quality["em"]["mean"] if quality else None,
            "quality_errors": quality["errors"] if quality else None,
            "perf": {
                level: {
                    **{key: _median(data["aggregate"], key) for key in HEADLINE_PERF_KEYS},
                    "error_flag": bool(data["aggregate"].get("error_flag")),
                }
                for level, data in (perf or {}).items()
            },
        },
    }
    _write_json(run_dir / "summary.json", summary)
    print(f"done: {run_dir / 'summary.json'} ({(finished - started).total_seconds():.0f} s)", flush=True)
    return run_dir

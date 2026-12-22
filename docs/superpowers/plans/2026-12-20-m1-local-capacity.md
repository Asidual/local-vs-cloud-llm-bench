# M1 Local capacity: implementation plan

_Spec: `docs/superpowers/specs/2026-12-20-benchmark-design.md` (sections 3 and 4). Status: proposed, waiting for the author's OK. One branch, `m1-local-capacity`, tests first for every task, one whole-branch review before the runs._

Goal: for the laptop (RTX A3000 12 GB), the largest number of concurrent chat users each setup serves within the SLO, with repeats, energy and charts, written up in `results/2026-12-m1-rtx-a3000/report.md`.

Already done (2026-12-20): `llmbench` client, metrics, run files and report; first single runs at concurrency 1/8/32 (Q8_0: 1/8/16) in `results/2026-12-m1-rtx-a3000/runs/`.

## Tasks

### T1 Repeats

- `llmbench run --repeats N` (default 1): repeat-major, every level of the sweep then again, so slow drift (thermals) spreads over all levels instead of hitting the last one. One run file per repeat, with `repeat` and `repeats` in `params`.
- `llmbench report` groups run files by target and parameters and shows, per level, the median of the repeats and the min–max range.
- Tests: grouping, median and range on hand-made run files; runs with different prompt sets or parameters are never grouped.

### T2 GPU power, clocks and temperature

- `GpuSampler` also reads `power.draw`, `clocks.sm`, `temperature.gpu` (same `nvidia-smi` call).
- Per level: mean and peak power, energy (integral of power over the level's wall time, J), joules per output token, min / max SM clock, peak temperature.
- `report` adds a "J/token" column and warns when the SM clock dropped by more than 15 % during a level (likely throttling).
- Tests: a fake reader with a scripted series; the integral on a known series; the throttling warning.

### T3 SLO and capacity

- `slo.toml` (committed): `ttft_p95_ms = 1000`, `tpot_p50_ms = 100`, `max_errors = 0`.
- `llmbench capacity <run files> [--slo slo.toml]`: per target, each level marked pass / fail with the failing condition, and the capacity (largest concurrency that passes in every repeat; levels above a failing one are shown but do not count).
- Default sweep becomes `1,2,4,8,12,16,24,32`.
- Tests: pass / fail per condition, "every repeat" rule, a non-monotone case (passes at 16, fails at 12) reported as such.

### T4 Charts

- `llmbench charts <run files> --out <dir>` writes SVG files with no extra dependency (hand-built SVG, like the voice repo's inline charts): (a) per-user tokens/s against concurrency with the SLO line, (b) TTFT p95 against concurrency with the SLO line, (c) total tokens/s against concurrency. One line per target, repeat range as a band.
- Colours and marks follow the dataviz skill; readable in light and dark (GitHub renders both).
- Tests: SVG is well-formed XML, one series per target, axis ranges cover the data, the SLO line is at the right value.

### T5 Ollama's TTFT tail

- The first runs show Ollama's TTFT p95 at 9.0 s (32 users) and 1.7 s (1 user) against 1.4 s and 0.2 s for llama.cpp.
- `report --by-prompt-size` splits TTFT by prompt size (short / medium / long) to see whether the tail is prefill of the long prompts or queueing.
- Check Ollama's own settings in the run (`OLLAMA_NUM_PARALLEL` really applied, `ollama ps` during the run, its log) and write the finding in the report, whatever it is.

### T6 Runs and report

- Before: `llmbench fetch --check`, mains power, Windows power plan noted, other GPU programs closed, `git status` clean.
- 3 repeats × the sweep for `llamacpp-q4km`, `llamacpp-q8` (to 16, its slot limit), `ollama-q4km`, with users arriving over a 5 s ramp (the CLI default); capacity comes from these.
- The burst case apart: 3 repeats × the sweep with `--arrival burst` for the same three setups, reported in its own rows.
- Changed on 2026-12-22: llama.cpp runs with `--kv-unified` (without it the server slows down at partial load once every slot has been used), and each block of runs starts with the GPU at 55 °C or less.
- `results/2026-12-m1-rtx-a3000/report.md`, written by hand around the generated tables: setup, method, capacity table, the charts, a three-line reading, limits. Run files committed under `runs/` (the first single runs are kept, labelled as superseded).
- README: the laptop's capacity as the first row of the headline table; `docs/STATUS.md` updated.

## Out of scope for M1

Cost per 1M tokens across setups (needs M3's cloud numbers; the laptop's energy per token is measured here), quality (M2), a long-context prompt mix (decided after M1).

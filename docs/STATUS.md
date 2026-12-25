# Project status

_Last updated: 2026-12-25_

## Done

- `llmbench` measuring tool (PR #1, merged 2026-12-20): one streaming client for every OpenAI-compatible server; TTFT, TPOT, inter-token latency, output throughput and peak VRAM per concurrency level; fixed 16-prompt set hashed into every run file; run files with git commit, host, server command and per-token timestamps; `report` with comparability warnings.
- First local runs (one run per setup, superseded by M1's repeats): llama.cpp b13548 Q4_K_M and Q8_0, Ollama 0.40.23 Q4_K_M, Llama 3.1 8B Instruct on the RTX A3000 Laptop 12 GB. Files and table in `results/2026-12-m1-rtx-a3000/`. Q4_K_M: 58 tokens/s for one user, 320 tokens/s total at 32 users (14 per user); Q8_0 37 % slower for one user; llama.cpp and Ollama within ~15 % at every level.
- Project set-up (PR #2, merged 2026-12-21): `CLAUDE.md`, design spec, M1 plan, `docs/SETUP.md`, `docs/ASSETS.md`, `models/manifest.toml` with `llmbench fetch` (sha256-checked downloads), CI running the unit tests on Linux and Windows, results moved to `results/2026-12-m1-rtx-a3000/`.
- M1 T1 repeats: `run --repeats N` runs the whole sweep N times (repeat-major), one run file per repeat; `report` groups the repeats of one setup and shows median (min–max) per level.
- M1 T2 GPU power, clocks and temperature: one `nvidia-smi` reading per sample; per level mean and peak power, energy (trapezoid integral), J per output token, SM clock min / median / max, peak temperature; `report` adds J/token and warns when the median clock is more than 15 % below the level's maximum.
- M1 T3 SLO and capacity: `slo.toml` (draft thresholds), `llmbench capacity` with pass / fail and the failing condition per level, capacity per setup; levels passing above a failing one are flagged and not counted. Default sweep now `1,2,4,8,12,16,24,32`. On the first runs: llama.cpp Q4_K_M 8, Q8_0 16 (highest level measured), Ollama Q4_K_M 0 (TTFT p95 1.7 s at one user).

- M1 T4 charts: `llmbench charts <run files> --out <dir>` writes three hand-built SVGs against concurrency (decode speed per user, TTFT p95, total throughput), median line with a band for the repeats' range, dashed SLO line.
- M1 T5 Ollama's TTFT tail: `report --by-prompt-size`. Finding (in `results/2026-12-m1-rtx-a3000/report.md`): not prefill, not a reload, but the first wave of a level, where all users start at the same instant; at 32 users Ollama's first 32 requests wait 8.3 s (llama.cpp 1.4 s), every later request is under 1 s on both. Ollama's one-user tail is a single 5.4 s stall.

- How users arrive (author's decision, 2026-12-21): main runs start a level's users over a 5 s ramp (`run --arrival ramp --ramp-s 5`, the default) and give the capacity; the burst (`--arrival burst`, all at once) is measured apart and shown in rows labelled "(burst)".
- M1 T6 runs and report (`results/2026-12-m1-rtx-a3000/report.md`): llama.cpp Q4_K_M holds the SLO at 32 users (highest level tested; 24 in a burst), Q8_0 at 16 (its slot limit), Ollama at 4 (2 in a burst). llama.cpp needs `--kv-unified`: the first runs without it were discarded.
- M1 merged into `main` (PR #3, 2026-12-25), without an independent code review.
- Which harness to keep (author's decision, 2026-12-25): `llmbench`, on `main`. The branch `m1-harness` holds another harness for the same milestone (`bench/`), with no published results; it stays as an archive and is not to be merged.

## In progress

- Nothing.

## Next

- Independent review of the M1 code, still to be done.
- M2 Quality after quantization; M3 Cloud (needs a budget); M4 Showcase.

## Open questions for the author

1. The framing and the SLO (TTFT p95 ≤ 1 s, decode p50 ≥ 10 tokens/s, no failures): keep, or change the thresholds?
2. Licence for the repository (none yet; `offline-voice-agent` uses MIT).
3. M3: which GPU provider and APIs, and what budget.
4. A second, long-context prompt mix (RAG-shaped, e.g. from `ai-act-navigator`): in M1, in M2, or not at all?

## Known issues

- Ollama shows the same slowdown at partial load as llama.cpp without `--kv-unified`; whether it has the same cause is not tested.
- The laptop throttles: 87–89 °C under load, and after hours of runs the same level can be 2–3 times slower.

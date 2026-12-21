# Project status

_Last updated: 2026-12-20_

## Done

- `llmbench` measuring tool (PR #1, merged 2026-12-20): one streaming client for every OpenAI-compatible server; TTFT, TPOT, inter-token latency, output throughput and peak VRAM per concurrency level; fixed 16-prompt set hashed into every run file; run files with git commit, host, server command and per-token timestamps; `report` with comparability warnings.
- First local runs (one run per setup, superseded by M1's repeats): llama.cpp b13548 Q4_K_M and Q8_0, Ollama 0.40.23 Q4_K_M, Llama 3.1 8B Instruct on the RTX A3000 Laptop 12 GB. Files and table in `results/2026-12-m1-rtx-a3000/`. Q4_K_M: 58 tokens/s for one user, 320 tokens/s total at 32 users (14 per user); Q8_0 37 % slower for one user; llama.cpp and Ollama within ~15 % at every level.
- Project set-up (branch `m1-project-setup`): `CLAUDE.md`, design spec, M1 plan, `docs/SETUP.md`, `docs/ASSETS.md`, `models/manifest.toml` with `llmbench fetch` (sha256-checked downloads), CI running the unit tests, results moved to `results/2026-12-m1-rtx-a3000/`.

## In progress

- Waiting for the author's review of the design spec (`docs/superpowers/specs/2026-12-20-benchmark-design.md`, section 9 lists the agent's calls) and of the M1 plan.

## Next

- M1 Local capacity (`docs/superpowers/plans/2026-12-20-m1-local-capacity.md`): repeats, GPU power and clocks, SLO and capacity, SVG charts, Ollama's TTFT tail, then 3 repeats × the sweep for three setups and the M1 report.
- M2 Quality after quantization; M3 Cloud (needs a budget); M4 Showcase.

## Open questions for the author

1. The framing and the SLO (TTFT p95 ≤ 1 s, decode p50 ≥ 10 tokens/s, no failures): keep, or change the thresholds?
2. Licence for the repository (none yet; `offline-voice-agent` uses MIT).
3. M3: which GPU provider and APIs, and what budget.
4. A second, long-context prompt mix (RAG-shaped, e.g. from `ai-act-navigator`): in M1, in M2, or not at all?

## Known issues

- Ollama's TTFT p95 is far above llama.cpp's (9.0 s against 1.4 s at 32 users; 1.7 s against 0.2 s at one user), not yet explained (M1 T5).
- Q8_0's per-user speed is higher at 16 users than at 8 in the single run; probably noise, to confirm with repeats.

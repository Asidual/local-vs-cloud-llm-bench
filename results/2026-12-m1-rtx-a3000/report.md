# M1 Local capacity: RTX A3000 Laptop 12 GB

_Status: first single runs only (2026-12-20). The capacity numbers, repeats, energy and charts come with the M1 plan (`docs/superpowers/plans/2026-12-20-m1-local-capacity.md`); until then these runs are preliminary._

## Setup

- Machine: Intel i7-12700H, 32 GB RAM, NVIDIA RTX A3000 Laptop GPU 12 GB, driver 596.72, Windows 11, mains power.
- Model: Llama 3.1 8B Instruct, GGUF Q4_K_M and Q8_0 (assets and sha256 in `docs/ASSETS.md`).
- Servers: llama.cpp b13548 (CUDA 13.5), flash attention, KV cache q8_0, 2,048 tokens per slot; Ollama 0.40.23 on the same Q4_K_M file, same per-request context and KV settings. Exact commands in each run file (`target.server_cmd`).
- Load: closed loop, at least `max(16, 4 × concurrency)` requests per level, fixed 16-prompt set (sha256 `26eb4282…` in every run file), temperature 0, at most 256 output tokens.
- Code: commit `84a2158`, no uncommitted changes; 0 failed requests in all runs.

## First runs (one run per setup)

| Setup | Concurrency | TTFT p50 | TTFT p95 | Per-user tok/s | Total tok/s | Peak VRAM |
|---|---|---|---|---|---|---|
| llama.cpp Q4_K_M | 1 | 45 ms | 205 ms | 58 | 56 | 9.0 GiB |
| llama.cpp Q4_K_M | 8 | 171 ms | 256 ms | 26 | 155 | 9.0 GiB |
| llama.cpp Q4_K_M | 32 | 260 ms | 1,421 ms | 14 | 320 | 9.0 GiB |
| llama.cpp Q8_0 | 1 | 56 ms | 219 ms | 36 | 36 | 9.9 GiB |
| llama.cpp Q8_0 | 8 | 191 ms | 259 ms | 18 | 115 | 9.9 GiB |
| llama.cpp Q8_0 | 16 | 208 ms | 370 ms | 20 | 198 | 9.9 GiB |
| Ollama Q4_K_M | 1 | 52 ms | 1,675 ms | 58 | 51 | 9.0 GiB |
| Ollama Q4_K_M | 8 | 159 ms | 194 ms | 28 | 175 | 9.0 GiB |
| Ollama Q4_K_M | 32 | 214 ms | 9,023 ms | 15 | 295 | 9.0 GiB |

Full generated table (TPOT p50 / p95, errors, host): [`table.md`](table.md). Run files with every token's timestamp: [`runs/`](runs/).

## Reading, with its limits

- One user: Q4_K_M decodes at ~58 tokens/s on either runtime; Q8_0 at ~36 (−37 %), as expected for a memory-bound decode with ~1.7× the weights.
- Batching raises total throughput (Q4_K_M: 56 → 320 tokens/s from 1 to 32 users) while each user's speed falls to a quarter (58 → 14 tokens/s), still above reading speed.
- Against the draft SLO (TTFT p95 ≤ 1 s, decode p50 ≥ 10 tokens/s, no failures): llama.cpp Q4_K_M passes at 1 and 8 users and fails at 32 on TTFT p95 (1.4 s); Q8_0 passes at every level it ran (up to 16, its slot limit); Ollama fails at 1 user on TTFT p95 (1.7 s), passes at 8 and fails at 32 (9.0 s). The capacity between the tested levels is what M1's sweep (1, 2, 4, 8, 12, 16, 24, 32) and repeats will find.
- One run per setup: differences of a few per cent, Ollama's TTFT tail and Q8_0's per-user speed rising from 8 to 16 users are not conclusions yet.

## Ollama's TTFT tail (M1 T5)

Split by prompt size (`llmbench report --by-prompt-size`) and by arrival order, from the same run files:

| Setup, users | First wave: median / max TTFT | Later requests: max TTFT |
|---|---|---|
| llama.cpp Q4_K_M, 32 | 1.41 / 1.44 s | 0.81 s |
| Ollama Q4_K_M, 32 | 8.31 / 9.81 s | 0.95 s |
| llama.cpp Q4_K_M, 8 | 0.25 / 0.26 s | 0.22 s |
| Ollama Q4_K_M, 8 | 0.19 / 0.20 s | 0.19 s |

- **It is not prefill.** At 32 users the TTFT p95 is the same for short, medium and long prompts (Ollama 8.7 / 9.0 / 9.4 s; llama.cpp 1.42 / 1.42 / 1.43 s).
- **It is not a model reload.** Ollama's log shows one model load, before the run's warm-up.
- **It is the first wave.** The closed loop starts all users at the same instant. At 32 users exactly the first 32 of 128 requests are slow; every later request gets its first token within 1 s on both runtimes. With the first wave being 25 % of a level's requests, TTFT p95 measures that burst. Ollama handles the simultaneous start about six times slower than llama.cpp (8.3 s against 1.4 s median), then serves the steady state as well as llama.cpp.
- **At one user**, Ollama's 1.7 s TTFT p95 is a single request (the 4th of 16, a short prompt) that waited 5.4 s; the other 15 took under 0.5 s. One stall, cause unknown; the repeats will show whether it recurs.

**Consequence for the capacity numbers.** With every user starting at once, the SLO verdict at high concurrency is decided by a burst that a team of people typing does not produce: llama.cpp Q4_K_M fails at 32 users only because of its first wave. Decision (2026-12-21): the M1 runs start a level's users over a 5 s ramp and take the capacity from those; the burst is measured apart and reported in its own rows.

# Local vs cloud LLM bench

**A 20-person team wants a private assistant on an open 8B model. Run it on a laptop GPU, rent a GPU server, or call an API?** This repository answers with measurements, not opinions: how many people each setup can serve at once while every one of them still gets a fluent chat, and what a million tokens costs.

> **Status (20 December 2026): M1 in progress.** The measuring tool is built and tested, and the first laptop runs are in. Next: the capacity sweep with repeats on the laptop (M1), then quality after quantization (M2), rented GPUs and APIs (M3), and the decision guide (M4). Progress: [`docs/STATUS.md`](docs/STATUS.md).

## The answer so far

| Setup | Users within the SLO | Cost per 1M output tokens | Status |
|---|---|---|---|
| Laptop, RTX A3000 12 GB, llama.cpp Q4_K_M | between 8 and 32 (passes at 8, fails at 32) | energy in M1, cost in M3 | first runs |
| Laptop, same GPU, Ollama Q4_K_M | 8 passes; 1 and 32 fail on TTFT p95 | energy in M1, cost in M3 | first runs, tail under investigation |
| Rented GPU, vLLM / SGLang | — | — | M3 |
| Hosted APIs | — | — | M3 |

**The SLO** (service level objective, the bar a chat must clear): first token within 1 second for 95 % of requests, then at least 10 tokens per second for the typical user (comfortable reading speed is 5–8), and no failed request. The design and the reasons for these thresholds: [`docs/superpowers/specs/2026-12-20-benchmark-design.md`](docs/superpowers/specs/2026-12-20-benchmark-design.md).

## First measurements (laptop)

Llama 3.1 8B Instruct on an RTX A3000 Laptop 12 GB; llama.cpp b13548 (CUDA) and Ollama 0.40.23 loading the same Q4_K_M file; at most 256 output tokens, temperature 0; one run per setup, so small differences are not conclusions yet.

| Setup | Users at once | First token, p50 / p95 | Tokens/s per user | Tokens/s total | Peak VRAM |
|---|---|---|---|---|---|
| llama.cpp Q4_K_M | 1 | 45 / 205 ms | 58 | 56 | 9.0 GiB |
| llama.cpp Q4_K_M | 8 | 171 / 256 ms | 26 | 155 | 9.0 GiB |
| llama.cpp Q4_K_M | 32 | 260 / 1,421 ms | 14 | 320 | 9.0 GiB |
| llama.cpp Q8_0 | 1 | 56 / 219 ms | 36 | 36 | 9.9 GiB |
| llama.cpp Q8_0 | 16 | 208 / 370 ms | 20 | 198 | 9.9 GiB |
| Ollama Q4_K_M | 1 | 52 / 1,675 ms | 58 | 51 | 9.0 GiB |
| Ollama Q4_K_M | 32 | 214 / 9,023 ms | 15 | 295 | 9.0 GiB |

- **Batching is the lever.** From 1 to 32 users the GPU's total output grows ×5.7 while each user's speed falls to a quarter, still faster than anyone reads.
- **Quantization trades memory for speed.** Q8_0 is 37 % slower than Q4_K_M for one user: decoding is limited by memory bandwidth, and Q8_0 reads ~1.7× more bytes per token.
- **The runtimes are close at the median** (within ~15 %), but Ollama's slowest 5 % of first tokens are far slower; why is an open M1 task.

Every row, its method and its limits: [`results/2026-12-m1-rtx-a3000/report.md`](results/2026-12-m1-rtx-a3000/report.md), with the run files that contain every token's timestamp.

## How it is measured

```mermaid
flowchart LR
    prompts[Fixed prompt set<br/>16 prompts, sha256] --> client[llmbench<br/>closed-loop clients<br/>1 to 32 at once]
    client -- OpenAI-compatible<br/>streaming API --> servers[llama.cpp · Ollama<br/>vLLM · SGLang · hosted APIs]
    servers -- token stream --> client
    gpu[nvidia-smi<br/>VRAM, power] --> run
    client --> run[Run file<br/>every token's time,<br/>commit, host, server command]
    run --> report[Report, capacity<br/>within the SLO, charts]
```

- **One client for every server.** llama.cpp, Ollama, vLLM, SGLang and most hosted APIs speak the same streaming API, so the same code measures all of them.
- **Per request:** time to first token (TTFT), time per output token after it (TPOT), every gap between tokens. **Per level:** total tokens per second and peak GPU memory. Percentiles p50 and p95.
- **Reproducible by construction:** the prompt set is fixed and hashed; models and binaries are pinned and sha256-checked (`models/manifest.toml`); every run file records the git commit, the hardware and the exact server command; published numbers come with their run files.

## Run it

Windows 11, an NVIDIA GPU with a CUDA 13 driver, [uv](https://docs.astral.sh/uv/). Full steps in [`docs/SETUP.md`](docs/SETUP.md).

```powershell
uv sync
uv run pytest -q                       # unit tests, no GPU needed
uv run llmbench fetch                  # ~14 GB: llama.cpp CUDA build and two GGUF files, sha256-checked
Copy-Item targets.example.toml targets.toml
bin\llama-server.exe -m models\Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf --alias llama-3.1-8b-instruct-q4km -ngl 99 -c 65536 --parallel 32 --kv-unified -fa on -ctk q8_0 -ctv q8_0 --port 8080
uv run llmbench run --target llamacpp-q4km     # in a second terminal
```

## Roadmap

| Milestone | What | Status |
|---|---|---|
| M1 Local capacity | Repeats, concurrency sweep 1–32, SLO capacity, energy per token, charts, on the laptop | in progress ([plan](docs/superpowers/plans/2026-12-20-m1-local-capacity.md)) |
| M2 Quality after quantization | Fixed evaluation set on FP16, Q8_0, Q4_K_M | next |
| M3 Cloud | vLLM and SGLang on a rented GPU, hosted APIs, cost per 1M tokens for every setup | after M2, with a set budget |
| M4 Showcase | Decision guide, headline chart, static results page | last |

## Repository map

- `src/llmbench/`: the client (`client.py`), metrics (`metrics.py`), load generator and run files (`runner.py`), prompt set (`prompts.py`), GPU sampling (`gpu.py`), reports (`report.py`), pinned downloads (`assets.py`), CLI.
- `tests/`: unit tests, no network or GPU (run in CI on Linux and Windows).
- `results/`: one folder per milestone and machine, with the report, the tables and the run files.
- `docs/`: [`STATUS.md`](docs/STATUS.md), [`SETUP.md`](docs/SETUP.md), [`ASSETS.md`](docs/ASSETS.md), and `superpowers/` with the design and the plan behind every change.

## Known limits

- One prompt mix (chat questions and short documents, prompts up to ~1,000 tokens); long-context workloads behave differently.
- One laptop: its thermals and power plan affect the numbers; M1 adds power, clock and temperature logging and repeats.
- Hosted APIs may serve a different quantization or hardware than they state; M2's quality check and M3's notes will say what is known.

## How it was built

Built off-hours on the author's own hardware, with Claude Code as a coding agent. Every change follows the same loop, recorded in `docs/superpowers/`: a written design approved by the author, an implementation plan, tests written first, an independent review, and a measurement before any claim.

# Local vs cloud LLM bench

**A 20-person team wants a private assistant on an open 8B model. Run it on a laptop GPU, rent a GPU server, or call an API?** This repository answers with measurements, not opinions: how many people each setup can serve at once while every one of them still gets a fluent chat, and what a million tokens costs.

> **Status (22 December 2026): M1 measured.** The laptop's capacity is in, with repeats, energy and charts. Next: quality after quantization (M2), rented GPUs and APIs (M3), and the decision guide (M4). Progress: [`docs/STATUS.md`](docs/STATUS.md).

## The answer so far

| Setup | Users within the SLO | Cost per 1M output tokens | Status |
|---|---|---|---|
| Laptop, RTX A3000 12 GB, llama.cpp Q4_K_M | **32** (highest level tested) | 0.06 kWh of GPU energy; cost in M3 | measured |
| Laptop, same GPU, llama.cpp Q8_0 | **16** (its memory limit) | 0.09 kWh of GPU energy; cost in M3 | measured |
| Laptop, same GPU, Ollama Q4_K_M | **4** | 0.41 kWh of GPU energy; cost in M3 | measured |
| Rented GPU, vLLM / SGLang | — | — | M3 |
| Hosted APIs | — | — | M3 |

**The SLO** (service level objective, the bar a chat must clear): first token within 1 second for 95 % of requests, then at least 10 tokens per second for the typical user (comfortable reading speed is 5–8), and no failed request. The design and the reasons for these thresholds: [`docs/superpowers/specs/2026-12-20-benchmark-design.md`](docs/superpowers/specs/2026-12-20-benchmark-design.md).

## Laptop measurements

Llama 3.1 8B Instruct on an RTX A3000 Laptop 12 GB; llama.cpp b13548 (CUDA) and Ollama 0.40.23 loading the same Q4_K_M file; at most 256 output tokens, temperature 0; median of 3 repeats.

![Decode speed per user against users at once](results/2026-12-m1-rtx-a3000/charts/decode_per_user.svg)

| Setup | Users at once | First token, p50 / p95 | Tokens/s per user | Tokens/s total |
|---|---|---|---|---|
| llama.cpp Q4_K_M | 1 | 48 / 96 ms | 57 | 55 |
| llama.cpp Q4_K_M | 8 | 70 / 83 ms | 38 | 255 |
| llama.cpp Q4_K_M | 32 | 127 / 223 ms | 17 | 485 |
| llama.cpp Q8_0 | 16 | 103 / 168 ms | 22 | 294 |
| Ollama Q4_K_M | 8 | 196 / 265 ms | 10 | 74 |
| Ollama Q4_K_M | 32 | 195 / 329 ms | 14 | 299 |

- **Batching is the lever.** From 1 to 32 users the GPU's total output grows 8.8 times, and each user still gets twice comfortable reading speed.
- **One server flag decides the result.** Without `--kv-unified`, llama.cpp's speed for 2 users halves once all its slots have been used. Repeating the sweep exposed it; a single run had hidden it.
- **Ollama is nearly as fast for one user and falls behind from two.** It shows the same slowdown; the cause is not established.
- **Heat is part of the answer.** The laptop's GPU runs at 87–89 °C and lowers its clock.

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
| M1 Local capacity | Repeats, concurrency sweep 1–32, SLO capacity, energy per token, charts, on the laptop | measured, in review ([plan](docs/superpowers/plans/2026-12-20-m1-local-capacity.md)) |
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
- One laptop: its thermals and power plan affect the numbers; power, clock and temperature are logged in every run.
- Hosted APIs may serve a different quantization or hardware than they state; M2's quality check and M3's notes will say what is known.

## How it was built

Built off-hours on the author's own hardware, with Claude Code as a coding agent. Every change follows the same loop, recorded in `docs/superpowers/`: a written design approved by the author, an implementation plan, tests written first, an independent review, and a measurement before any claim.

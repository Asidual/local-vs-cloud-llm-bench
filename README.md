# Local vs cloud LLM bench

When does running a model yourself beat calling an API? This repository holds a reproducible benchmark that answers the question with numbers, rather than opinions.

> **Status: phase 1 measured (20 December 2026).** First local results below; one run per configuration, so small differences are not yet meaningful. Next: repeat runs, then phase 2 (quality after quantization).

## Phase 1 results

Llama 3.1 8B Instruct, RTX A3000 Laptop 12 GB (driver 596.72), on mains power; llama.cpp b13548 (CUDA 13.5), Ollama 0.40.23 on the same Q4_K_M file; 256 output tokens at most, temperature 0. Full table, including p95: [`results/phase1.md`](results/phase1.md); run files with every token's timestamp: [`results/published/phase1/`](results/published/phase1/).

| Setup | Concurrency | TTFT p50 | Per-user tok/s | Total tok/s | Peak VRAM |
|---|---|---|---|---|---|
| llama.cpp Q4_K_M | 1 | 45 ms | 58 | 56 | 9.0 GiB |
| llama.cpp Q4_K_M | 8 | 171 ms | 26 | 155 | 9.0 GiB |
| llama.cpp Q4_K_M | 32 | 260 ms | 14 | 320 | 9.0 GiB |
| llama.cpp Q8_0 | 1 | 56 ms | 36 | 36 | 9.9 GiB |
| llama.cpp Q8_0 | 8 | 191 ms | 18 | 115 | 9.9 GiB |
| llama.cpp Q8_0 | 16 | 208 ms | 20 | 198 | 9.9 GiB |
| Ollama Q4_K_M | 1 | 52 ms | 58 | 51 | 9.0 GiB |
| Ollama Q4_K_M | 8 | 159 ms | 28 | 175 | 9.0 GiB |
| Ollama Q4_K_M | 32 | 214 ms | 15 | 295 | 9.0 GiB |

What the numbers say so far:

- **One user:** Q4_K_M decodes at ~58 tokens/s on either runtime; Q8_0 at ~36 (−37 %), as expected for a memory-bound decode with ~1.7× the weights.
- **Many users:** batching multiplies total throughput (Q4: 56 → 320 tok/s from 1 to 32 users, ×5.7) while each user's speed falls to a quarter. At 32 users each still gets ~14 tok/s, faster than reading speed.
- **llama.cpp vs Ollama** on the same file: within ~15 % at every level, in both directions (Ollama ahead at 8 users, llama.cpp at 32); one run each is not enough to call a winner.
- **Tails:** Ollama's TTFT p95 at 32 users is 9.0 s against 1.4 s for llama.cpp, and 1.7 s at one user; not yet explained (scheduling or a slow first request), to check with repeat runs before reading anything into it.
- **Peak VRAM** is the whole card, weights plus the KV cache allocated at start, so it does not grow with concurrency.
- **Caveat:** Q8_0 ran with 16 slots (VRAM), and its per-user speed at 16 (20 tok/s) above the one at 8 (18) is within run-to-run noise until repeats show otherwise.

## What will be compared

- **Local, single machine:** llama.cpp at two quantization levels (Q4_K_M and Q8_0), and Ollama, on a laptop with an NVIDIA RTX A3000 (12 GB) via CUDA, Intel i7-12700H, 32 GB RAM.
- **Self-hosted on a rented GPU:** vLLM and SGLang serving the same open-weight model.
- **Hosted APIs:** managed models of comparable size and quality.

All setups serve Llama 3.1 8B Instruct (or the closest hosted equivalent), and llama.cpp and Ollama load the very same GGUF file, so the runtimes are compared on identical weights.

## Phases

1. **Local latency and throughput** (first runs done, repeats next): llama.cpp Q4_K_M and Q8_0, Ollama Q4_K_M, at concurrency 1, 8 and 32 (16 for Q8_0).
2. **Quality after quantization:** the same evaluation set on every quantization.
3. **Cloud:** vLLM and SGLang on a rented GPU, hosted APIs, cost per 1M tokens; results table, charts and decision guide.

## Measurements

| Metric | Definition |
|---|---|
| TTFT | Request sent → first content token received |
| TPOT | (last token − first token) / (output tokens − 1), per request: the decode speed one user sees |
| ITL | Every gap between consecutive streamed tokens, over all requests |
| Output throughput | All output tokens of a concurrency level / its wall time |
| Peak VRAM | Highest `memory.used` of the GPU during the level, sampled every 0.25 s with `nvidia-smi` |

Latencies are reported as p50 and p95. Throughput is measured at concurrency 1, 8 and 32 with a closed loop: `c` clients, each sending its next request as soon as the previous one finishes, at least `max(16, 4 × c)` requests per level. Every server is reached through the same OpenAI-compatible streaming API, so one client measures every setup the same way.

The prompt set is fixed in code (`src/llmbench/prompts.py`): 10 short questions, 4 passages with a task (~300 tokens) and 2 long prompts with all passages (~1,000 tokens), interleaved. Generation uses temperature 0, seed 0 and at most 256 output tokens.

## What a run file records

Each run writes `results/raw/<time>_<target>.json` with the git commit (and whether the code was uncommitted), the host (CPU, RAM, GPU, driver), the target and the exact command its server was started with, the parameters, the prompt set's sha256, a summary per concurrency level and every request's token timestamps, so the numbers can be recomputed. `llmbench report` warns when runs are not comparable: different prompt sets, parameters or machines, failed requests, token counts without a usage block.

## Phase 1: run it

Requirements: [uv](https://docs.astral.sh/uv/), an NVIDIA GPU with a recent driver, [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) (Windows CUDA build: `llama-*-bin-win-cuda-*-x64.zip` plus the matching `cudart-*` zip, unpacked in `bin/`), [Ollama](https://ollama.com), and the GGUF files in `models/`:

- `Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf` (~4.9 GB) and `Meta-Llama-3.1-8B-Instruct-Q8_0.gguf` (~8.5 GB), from [bartowski/Meta-Llama-3.1-8B-Instruct-GGUF](https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF) (Llama 3.1 Community License).

```powershell
uv sync
uv run pytest
Copy-Item targets.example.toml targets.toml
```

llama.cpp, one quantization at a time (the exact command of each target is in `targets.toml`):

```powershell
bin\llama-server.exe -m models\Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf --alias llama-3.1-8b-instruct-q4km -ngl 99 -c 65536 --parallel 32 -fa on -ctk q8_0 -ctv q8_0 --port 8080
uv run llmbench check --target llamacpp-q4km
uv run llmbench run --target llamacpp-q4km
```

Ollama, on the same GGUF, as a second server on port 11435 (the tray app on 11434 keeps its own settings; it holds no model in memory while idle):

```powershell
"FROM ./Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf" | Out-File -Encoding ascii models\Modelfile.q4km
$env:OLLAMA_HOST="127.0.0.1:11435"; $env:OLLAMA_NUM_PARALLEL=32; $env:OLLAMA_CONTEXT_LENGTH=2048; $env:OLLAMA_FLASH_ATTENTION=1; $env:OLLAMA_KV_CACHE_TYPE="q8_0"; ollama serve
```

In a second terminal:

```powershell
$env:OLLAMA_HOST="127.0.0.1:11435"; ollama create llama31-8b-q4km-bench -f models\Modelfile.q4km
uv run llmbench run --target ollama-q4km
```

The Modelfile sets no chat template: recent Ollama versions read it from the GGUF metadata. Check one answer with `ollama run llama31-8b-q4km-bench` before measuring.

Table of all runs:

```powershell
uv run llmbench report (Get-ChildItem results\raw\*.json | ForEach-Object FullName) --out results\phase1.md
```

Close other GPU programs (browsers with hardware acceleration, games) before a run, and keep the laptop on mains power: both change the numbers.

## Output

- One results table, plus charts of latency against concurrency and quality against cost.
- A short decision guide: which setup wins for a single user, for a small team, under heavy traffic, and under privacy constraints.
- Scripts and configuration to re-run everything on your own hardware.

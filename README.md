# Local vs cloud LLM bench

When does running a model yourself beat calling an API? This repository holds a reproducible benchmark that answers the question with numbers, rather than opinions.

> **Status: phase 1 in progress (December 2026).** The measuring tool is built and tested (`llmbench`); no results yet. Next: the first local runs on llama.cpp and Ollama.

## What will be compared

- **Local, single machine:** llama.cpp at two quantization levels (Q4_K_M and Q8_0), and Ollama, on a laptop with an NVIDIA RTX A3000 (12 GB) via CUDA, Intel i7-12700H, 32 GB RAM.
- **Self-hosted on a rented GPU:** vLLM and SGLang serving the same open-weight model.
- **Hosted APIs:** managed models of comparable size and quality.

All setups serve Llama 3.1 8B Instruct (or the closest hosted equivalent), and llama.cpp and Ollama load the very same GGUF file, so the runtimes are compared on identical weights.

## Phases

1. **Local latency and throughput** (in progress): llama.cpp Q4_K_M and Q8_0, Ollama Q4_K_M, at concurrency 1, 8 and 32.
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
uv run llmbench report (Get-ChildItem results\raw\*.json) --out results\phase1.md
```

Close other GPU programs (browsers with hardware acceleration, games) before a run, and keep the laptop on mains power: both change the numbers.

## Output

- One results table, plus charts of latency against concurrency and quality against cost.
- A short decision guide: which setup wins for a single user, for a small team, under heavy traffic, and under privacy constraints.
- Scripts and configuration to re-run everything on your own hardware.

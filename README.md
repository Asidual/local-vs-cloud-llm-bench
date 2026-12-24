# Local vs cloud LLM bench

When does running a model yourself beat calling an API? This repository will hold a reproducible benchmark that answers the question with numbers, rather than opinions.

> **Status: local harness built, no results yet (December 2026).** This branch, `m1-harness`, holds the `bench` package: it runs local llama.cpp and Ollama backends and builds the report. The measuring runs of milestone 1 have not been done here.
>
> The `main` branch carries a **different** harness for the same milestone (`src/llmbench/`), with its own results. Which one to keep is still to be decided; do not merge the two as they are.

## What will be compared

- **Local, single machine:** llama.cpp at several quantization levels (for example Q4 and Q8), and Ollama, on a consumer AMD APU via Vulkan.
- **Self-hosted on a rented GPU:** vLLM and SGLang serving the same open-weight model.
- **Hosted APIs:** managed models of comparable size and quality.

## Measurements

- Time to first token and inter-token latency, as p50 and p95.
- Throughput at concurrency 1, 8 and 32.
- Peak memory (VRAM or unified memory).
- Quality change after quantization, on a fixed evaluation set.
- Cost per 1M tokens, including GPU rental time for the self-hosted setups.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and, for the local backends, Windows with a Vulkan GPU. Run everything from the repository root.

```
uv sync
uv run pytest
uv run bench fetch-data
uv run bench run configs/local-llamacpp-q4.yaml
uv run bench report
```

- **Before the first run,** download llama.cpp and the Q4_K_M model listed in [docs/inventory.md](docs/inventory.md) into the paths shown there. `scripts/local/download-models.ps1` fetches the Q8_0 and BF16 files, `scripts/local/ollama-import.ps1` imports the Q4_K_M file into Ollama.
- **`bench run`** starts the backend, measures quality and performance and writes `results/<run-id>/`. `--limit N` makes a short smoke run, not a result; `--phases quality` or `--phases perf` runs one part.
- **`bench report`** builds tables and charts in `reports/` from the latest complete runs.

Known limits of the local setups:

- Memory is measured for the whole GPU, not per process: close other programs that use it.
- Ollama 0.40.16 ran on the CPU only on the reference machine. Check that `engine.log` names a Vulkan device before using its numbers.
- Ollama cannot force the output length or switch off its prefix cache, so its performance numbers are not measured exactly like llama.cpp's.

## Output

- One results table, plus charts of latency against concurrency and quality against cost.
- A short decision guide: which setup wins for a single user, for a small team, under heavy traffic, and under privacy constraints.
- Scripts and configuration to re-run everything on your own hardware.

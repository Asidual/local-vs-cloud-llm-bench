# Local vs cloud LLM bench

When does running a model yourself beat calling an API? This repository will hold a reproducible benchmark that answers the question with numbers, rather than opinions.

> **Status: planning (December 2026).** No code or results yet. This README is the plan.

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

## Output

- One results table, plus charts of latency against concurrency and quality against cost.
- A short decision guide: which setup wins for a single user, for a small team, under heavy traffic, and under privacy constraints.
- Scripts and configuration to re-run everything on your own hardware.

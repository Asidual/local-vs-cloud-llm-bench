# Local vs cloud LLM bench — design

- **Date:** 2026-12-02
- **Status:** approved by the author on 2026-12-02
- **Author of decisions:** the repository owner. Items marked *(agent's call)* were proposed by the coding agent and not explicitly decided by the author; they can be overturned at review.

## 1. Intent

Answer, with measured numbers, one question: **when does running an open-weight model yourself beat calling an API?**

The repository is a portfolio piece for an AI Engineer. Job ads for serving roles ask for having *chosen and tuned* a serving engine, "not just run it with defaults", and the most persuasive proof of judgment is a measured local/open-vs-API comparison on quality, cost and latency over a fixed eval set. The portfolio's common thread: *pick the smallest model that passes the evals, put it where it belongs (on-device or cloud), and prove it with numbers.*

Success means a reader can look at one table, two charts and a short decision guide and know which placement to pick for their situation, and can re-run everything from the scripts.

## 2. Goals, non-goals, anti-goals

**Goals**

- Compare the *same* open-weight model across local (AMD APU), self-hosted (rented NVIDIA GPU) and hosted API placements, plus one small proprietary API as a quality/cost reference.
- Measure: time to first token (TTFT) and inter-token latency (ITL) at p50/p95; throughput at concurrency 1, 8 and 32; peak memory; quality loss from quantization on a fixed eval set; cost per 1M tokens including GPU rental.
- Show tuning of vLLM and SGLang: defaults vs tuned, with what changed and why.
- Record versions, flags, model hashes and hardware for every run.
- Publish first numbers early (local + API, no GPU needed), then deepen.

**Non-goals**

- Not a model leaderboard: one model family, chosen for comparability, not to crown a model.
- No long-context study (prompts stay under ~2k tokens), no RAG retrieval, no tool calling.
- No multi-GPU, no Kubernetes, no autoscaling.
- No ROCm path on this machine in phase 1 (Vulkan only, as decided).

**Anti-goals** (the project fails if any of these happens, even if code works)

- A number published without its run metadata, or that cannot be regenerated from committed raw data.
- Flattering numbers from prompt/prefix caching, warm caches or cherry-picked runs.
- Calling a difference "quantization loss" when the model, template or prompt also changed.
- Spending outside the budget, or spending before checking the price on the provider's page.
- Any employer or client material (code, data, prompts, model names, details).

## 3. Constraints

- **Hardware, local:** the dev machine `dev-apu` (see `docs/inventory.md`): AMD Ryzen AI MAX PRO 390, Radeon 8050S iGPU, 64 GB unified memory (47.8 GB visible to Windows; llama.cpp reports 48,922 MiB usable by Vulkan). Windows 11. Published local numbers come from this machine (author's decision).
- **No Docker on the dev machine.** Local engines run natively. Docker may be used on the rented GPU.
- **Hardware, cloud:** a rented NVIDIA GPU on Vast.ai (author already uses it).
- **Budget:** 20–30 EUR/month across APIs and GPUs; prices checked on provider pages and logged in `docs/inventory.md` before any spend.
- **Language:** repository content in English.
- **Commits:** Conventional Commits (see `CLAUDE.md`); commit and push only with the author's agreement.
- **Time:** about one week to first published numbers, then iterate.
- **Models must pass the author's employer-veto check.** Confirmed for the three models below; any new model needs the same check.

## 4. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| **A** | **One measurement client written for this project**, talking to every backend through the OpenAI-compatible streaming API (llama-server, Ollama, vLLM, SGLang, DeepInfra, Gemini's OpenAI-compatible endpoint); per-backend launch scripts with pinned flags; JSONL results + metadata; separate analysis step. | Same definitions of TTFT/ITL/throughput everywhere; full control of cache-busting and output length; runs natively on Windows. Costs some code, and the client must be validated. | **Chosen by the author.** Validated once against `vllm bench serve` on the GPU; the gap is reported. |
| B | Each engine's own benchmark tool (`llama-bench`, `vllm bench serve`, `sglang.bench_serving`) plus a separate API script. | Familiar, credible tools, but each defines metrics differently, so cross-engine numbers are not comparable; Ollama and APIs are not covered. | Rejected as the main path; `llama-bench` and `vllm bench serve` are kept as cross-checks. |
| C | Third-party load generator (GuideLLM, LLMPerf, AIPerf). | Less code, but uneven support for llama.cpp/Ollama/Gemini and Windows, heavy dependencies often assuming Docker, and it hides the tuning work the project is meant to show. | Rejected. |

## 5. What is compared

### 5.1 Models (author's decision)

| Phase | Model | Why |
|---|---|---|
| 1 (main) | `Qwen/Qwen3.5-9B` (Apache-2.0) | Most-downloaded open model in the 8–9B class; supported by llama.cpp, Ollama, vLLM and SGLang; served by several API providers. Hybrid Gated DeltaNet + attention architecture; thinking mode on by default (disabled for this benchmark). |
| 1 (backup/control) | `ibm-granite/granite-4.2-8b` (Apache-2.0) | Plain dense transformer with an official GGUF. Used if Qwen3.5-9B misbehaves on a backend, or as a control to separate architecture effects from engine effects. Not run by default. |
| 2 | `Qwen/Qwen3.6-35B-A3B` (Apache-2.0) | MoE, ~3B active: the case where a large-memory APU should shine. Same family as phase 1. |

Phase 2 is a follow-up and is described only in §12.

### 5.2 Configurations, phase 1

| ID | Placement | Engine | Weights | Notes |
|---|---|---|---|---|
| `local-llamacpp-q4` | dev-apu | llama.cpp `llama-server`, Vulkan | GGUF Q4_K_M | build pinned (currently b12924) |
| `local-llamacpp-q8` | dev-apu | llama.cpp `llama-server`, Vulkan | GGUF Q8_0 | |
| `local-llamacpp-bf16` | dev-apu | llama.cpp `llama-server`, Vulkan | GGUF BF16 | local quality reference (~18 GB) |
| `local-ollama-q4` | dev-apu | Ollama (Vulkan backend) | **the same Q4_K_M GGUF file**, imported via a Modelfile | isolates Ollama's overhead from file differences *(agent's call)*; Ollama's own library tag may be added as a secondary row |
| `gpu-vllm-default` | Vast.ai GPU | vLLM | HF BF16 | engine defaults (except settings required for correctness/fairness, see §7) |
| `gpu-vllm-tuned` | Vast.ai GPU | vLLM | HF BF16 (and FP8 if it helps) | tuned per §8 |
| `gpu-sglang-default` | Vast.ai GPU | SGLang | HF BF16 | |
| `gpu-sglang-tuned` | Vast.ai GPU | SGLang | HF BF16 (and FP8 if it helps) | |
| `api-deepinfra` | hosted | DeepInfra (OpenAI-compatible) | provider's choice (unknown precision) | same model served by a provider *(agent's call: direct provider rather than OpenRouter, to keep routing latency out; OpenRouter may be a secondary row)* |
| `api-gemini-flash-lite` | hosted | Gemini API, free tier | proprietary | quality/cost reference (author's decision: free tier, no paid Gemini budget); thinking disabled or minimal; concurrency limited by free-tier quotas; cost charts use the paid list price |

**Fallback for the same-model API row** *(agent's call)*: if DeepInfra does not serve Qwen3.5-9B with thinking off, try the next direct provider that does (from the OpenRouter provider list for the model); if none, use OpenRouter pinned to a single provider (`provider.order` + `allow_fallbacks: false`) and label the row with the provider's name. Never substitute a different model or size under this row; if no route works, the row is dropped and the README says why.

**Accounts and keys:** the author creates the DeepInfra account, the Gemini API key and the Vast.ai instance, and puts keys in `.env`; the agent never creates accounts or enters payment details.

**GPU sessions (author's decision):** the author rents the Vast.ai instance and gives the agent SSH access; the agent installs the engines, runs the sweeps, copies `results/` back to the repo and tells the author when the instance can be destroyed. Each session has a spending cap of **5 EUR** *(agent's proposal)*: the agent logs the hourly price before starting, tracks elapsed time, and stops to ask before the cap would be exceeded. `scripts/gpu/` stays a re-runnable script set so readers can reproduce the runs without the agent.

GGUF source: `unsloth/Qwen3.5-9B-GGUF` at a pinned revision (Q4_K_M already downloaded and hashed). *(Agent's call; alternative: quantize ourselves from the BF16 GGUF with `llama-quantize` for full provenance — acceptable if the builder prefers it, but the files and hashes must be logged either way.)*

GPU choice *(agent's call)*: a single 24 GB-class card (e.g. RTX 4090 or L4/A10) is enough for a 9B BF16 model with KV cache at concurrency 32 with ~2k-token sequences. The exact card is picked at rental time by price/hour and availability, recorded in run metadata, and kept the same for all GPU runs of a phase.

## 6. Workload and eval set

### 6.1 Task

Question answering over a provided text with a short answer (author accepted the proposal). It resembles a RAG answer step, needs no LLM judge, and connects to the sibling project `ai-act-navigator`.

### 6.2 Dataset *(agent's call)*

**HotpotQA, distractor setting, validation split** — `hotpotqa/hotpot_qa`, config `distractor`, pinned revision (currently `1908d6afbbead072334abe2965f91bd2709910ab`), CC BY-SA 4.0. Each item has 10 paragraphs (2 gold + 8 distractors, roughly 1–1.5k tokens) and a short answer.

- The dataset is fetched by script at the pinned revision; it is **not** redistributed in the repo. Only the list of sampled item IDs and the prompt template are committed.
- Quality set: a fixed random sample of **500** items (seeded), used for every configuration.
- Prompt: fixed system prompt ("answer with a short phrase from the text, no explanation"), paragraphs rendered with titles, then the question. Same text for every backend; chat template applied by each engine. Thinking disabled on every backend that has it (`chat_template_kwargs: {"enable_thinking": false}` for Qwen on llama.cpp/vLLM/SGLang; the provider's equivalent on DeepInfra; Gemini's thinking budget set to its minimum). Temperature 0, `max_tokens` 64.
- Metrics: exact match and token F1 with the standard SQuAD/HotpotQA answer normalization; yes/no questions included. 95% confidence intervals by bootstrap; differences vs the BF16 reference by **paired** bootstrap over the same 500 items.
- **Pass bar** *(agent's call, used by the decision guide)*: a configuration "passes" if its F1 is within 2.0 points of the BF16 reference **and** the lower bound of the paired 95% CI of the difference is above −3.0 points. Configurations that fail are still reported, and the decision guide never recommends one. The bar is stated in the README so readers can apply their own.
- Quantization loss = quality of Q4/Q8 minus BF16, same engine (llama.cpp), same prompts. Cross-engine quality differences (vLLM vs llama.cpp BF16, provider vs self-hosted) are reported separately and labelled as engine/provider effects, not quantization.

### 6.3 Performance workload

Performance runs reuse HotpotQA contexts as prompts but force a fixed output length, because short natural answers make ITL meaningless (smoke-test lesson).

- Prompts: HotpotQA items not in the quality sample, each made unique (a per-request random ID line at the start) so no engine can reuse a cached prefix. Prefix caching also disabled where the engine allows it (`cache_prompt: false` on llama-server, `--no-enable-prefix-caching` on vLLM, `--disable-radix-cache` on SGLang) — both measures, belt and braces.
- Output: instruction to write a long answer, `max_tokens` 256, plus `ignore_eos`/`min_tokens` where the backend supports it so every request generates exactly 256 tokens. Where it is not supported (APIs), actual output lengths are recorded and reported.
- Load model: closed loop. N concurrent workers (N = 1, 8, 32), each sends its next request as soon as the previous one finishes. Per level: a warm-up of max(4, N) requests discarded, then a measured window of at least max(50, 4N) requests *(agent's call on counts)*.
- Repetitions: 3 independent repetitions per configuration and level; report the median of the per-repetition p50/p95 plus the min–max spread.
- Gemini free tier: concurrency levels above what its quota allows are skipped and marked "not measured (quota)".

## 7. Measurement definitions

All timing on the client, with a monotonic clock, from the moment the HTTP request is sent.

| Metric | Definition |
|---|---|
| TTFT | Time to the first streamed chunk that contains non-empty content. |
| ITL | Gaps between consecutive content chunks. Reported, but with a caveat: some servers/providers pack several tokens per chunk. |
| TPOT | (time of last content chunk − TTFT) / (output tokens − 1), using the server-reported token count. **TPOT is the primary "time between tokens" metric**, because it is robust to chunk packing. |
| E2E latency | Time to the end of the stream. |
| Output throughput | Total output tokens / wall time of the measured window, per concurrency level. Also requests/s. |
| Peak memory | Local: peak of the Windows "GPU Adapter Memory" counters (dedicated + shared usage) for the server process, sampled ≥ 2 Hz during the run, plus process working set. GPU: peak `nvidia-smi` memory used, sampled ≥ 2 Hz. APIs: not applicable. |
| Errors | Count and rate of failed/timeout/rate-limited requests; a level with > 1% errors is flagged. |

Where the client runs:

- Local configs: client on the same machine (localhost).
- GPU configs: client **on the rented machine** (localhost), so numbers measure the engine. Round-trip time from the author's connection to the GPU host is measured separately and reported, so a reader can add it.
- APIs: client on the dev machine over the author's connection; RTT to the endpoint measured and reported. This asymmetry is stated in the README.

Validation of the client: on the GPU, run `vllm bench serve` with matched settings once, compare TTFT/TPOT/throughput with the client's numbers, and report the gap. Locally, compare the client's prompt-processing and generation rates with `llama-bench` at matched lengths.

## 8. Tuning of vLLM and SGLang

The "default" row uses each engine's defaults, except the fairness settings above (prefix caching off, thinking off, same max model length). The "tuned" row is the best configuration found by a small, documented sweep *(agent's call on the knobs)*:

- vLLM: `--max-num-seqs`, `--max-num-batched-tokens` (chunked prefill budget), `--gpu-memory-utilization`, `--kv-cache-dtype fp8`, FP8 weights (`--quantization fp8`) as an extra variant, CUDA graph capture sizes.
- SGLang: `--max-running-requests`, `--chunked-prefill-size`, `--mem-fraction-static`, `--kv-cache-dtype fp8_e5m2`, FP8 weights, `--schedule-policy`.
- Objective: maximize output throughput at concurrency 32 subject to p95 TTFT no worse than the default's at concurrency 8. The README shows defaults vs tuned and explains each change that mattered.
- FP8 variants also go through the quality eval, since they change numerics.
- Qwen3.5-9B is a vision-language model; serve it text-only on both engines (exact flags to be verified by the builder against the engine docs) and record the flag.

llama.cpp/Ollama get a lighter version of the same idea: parallel slots (`-np`) and batch sizes for concurrency 8/32, with the chosen values recorded. The smoke test showed flash attention is auto-disabled for this architecture on Vulkan; this is reported, not worked around.

## 9. Cost model

- **APIs:** list price per 1M input and output tokens, checked on the provider page on the run date and logged. Cost of the benchmark's own token mix (≈1.3k input : 256 output for performance; ≈1.3k : ≤64 for quality) is reported as a blended $/1M output tokens and as $ per 1,000 requests.
- **Rented GPU:** hourly price paid (from the Vast.ai invoice/console, logged) ÷ measured throughput → $/1M output tokens **at each concurrency level**, i.e. at the utilization that level represents. Also report the cost of the whole benchmark session (setup time included), since that is what the author actually paid.
- **Break-even:** the main "when does it pay off" chart *(assumptions are the agent's call)*:
  - x axis: requests/day (log scale) of the benchmark's request shape; y axis: EUR/day.
  - **API lines:** linear in requests/day at list price. Primary comparison is `api-deepinfra` (same model); Gemini Flash-Lite is a second line at its **paid** list price (the free tier is not a production option; its $0 is mentioned in text only).
  - **GPU 24/7 line:** flat at 24 × hourly price while demand fits in capacity; capacity = throughput of the tuned engine at the concurrency level whose p95 TTFT stays under a 2 s target (falls back to c=8 if c=32 misses it). Steps up by one more GPU when demand exceeds capacity.
  - **GPU on-demand line:** hours billed = demand ÷ capacity, plus measured startup (boot + engine start + model load) per session, with Vast.ai's actual billing granularity; one session per day assumed and stated.
  - **Local APU line:** electricity only (flat per active hour), plus a dashed line with the amortization assumption; capacity from the local c=1/c=8 measurements, so the line ends where the APU saturates.
  - Requests are assumed spread evenly over the active hours; a short note shows how a peaky day (all traffic in 8 hours) moves the GPU lines.
- **Local APU:** marginal cost = electricity. Without a wall-power meter, estimate from the APU's configured power limit (or software-reported package power if available) × run time × an Italian household electricity price (source and date logged), clearly labelled as an estimate. Hardware amortization is shown separately as an optional line with the assumption spelled out (purchase price share, lifetime), never mixed into measured numbers.
- Currency: native USD where providers bill in USD, converted to EUR with the ECB rate of the run date (logged) where shown in EUR.

## 10. Outputs

- `results/<run-id>/`: raw per-request JSONL, `meta.json` (git commit of the harness, engine version and flags, model file and hash, hardware, driver, OS, power mode, date, prices used), and a summary CSV. Committed (small).
- One results table (README and `reports/results.md`), generated from `results/`.
- Charts (PNG + the CSV behind them), generated by script: TTFT p95 and TPOT p95 vs concurrency per configuration; output throughput vs concurrency; quality (F1 with CI) vs cost per 1M tokens; break-even requests/day.
- Decision guide in the README for four scenarios: single user (concurrency 1, privacy-neutral), small team (~8 concurrent peaks), high traffic (32+ sustained), privacy constraints (data cannot leave the machine/perimeter). Each recommendation cites the numbers it relies on.
- README sections in this order: problem, method, results, choices and trade-offs, where it breaks, costs, how to run it, use of coding agents, next steps.

## 11. Repository layout and run flow *(agent's call)*

```
bench/            Python package (uv-managed): client, workloads, dataset loader, metrics, memory samplers, cost model, report/plots
configs/          one YAML per configuration (engine, launch flags, model path/hash, endpoint, concurrency levels)
scripts/local/    PowerShell launchers for llama-server and Ollama on Windows
scripts/gpu/      bash setup + launchers for the rented box (Docker allowed there), incl. a teardown checklist
results/          raw runs (committed)
reports/          generated tables and charts (committed)
docs/             inventory, specs, plans
```

One command per configuration runs: launch/attach engine → health check → record metadata → warm-up → quality eval (if enabled) → performance sweep (1/8/32 × 3) → stop engine → write summary. A separate command builds tables and charts from everything in `results/`. Unit tests cover metric computation (TTFT/TPOT from synthetic streams), answer normalization and scoring, bootstrap, and cost arithmetic. Secrets only via `.env` (git-ignored) with `.env.example` committed.

Every download (models, datasets, tools) and every spend is added to `docs/inventory.md` in the same change.

## 12. Milestones

1. **M1 — local first numbers:** harness, quality eval and performance sweep on `local-llamacpp-q4/q8/bf16` and `local-ollama-q4`; tables and first charts; README v0.1 with real local numbers.
2. **M2 — APIs:** `api-deepinfra` and `api-gemini-flash-lite`; first local-vs-API table and quality-vs-cost chart; first decision guide draft. *First public "local vs cloud" numbers.*
3. **M3 — rented GPU:** vLLM and SGLang, default and tuned; client validation against `vllm bench serve`; cost per 1M tokens and break-even chart; full decision guide.
4. **M4 — MoE follow-up:** repeat the matrix with `Qwen3.6-35B-A3B` (local Q4 and, if it fits in the ~48 GB Vulkan budget, Q8; GPU needs a larger card, e.g. 48 GB with FP8 or 80 GB with BF16 — priced before renting).

## 13. Where it may break (to be confirmed and reported)

- Vulkan support for Gated DeltaNet in llama.cpp is weeks old; performance may change with newer builds (build pinned and reported).
- Ollama's Vulkan backend and its bundled llama.cpp version may lag behind upstream.
- API providers may quantize or change models silently; provider quality is measured, not assumed.
- Gemini free-tier quotas cap concurrency and may throttle; free-tier latency may not reflect the paid tier.
- Laptop-class thermals/power modes affect local numbers; power mode and AC power are recorded, and repetitions expose drift.
- Windows GPU memory counters on a UMA device may not separate model weights from other usage cleanly.

## 14. Left to the builder

- Exact text-only serving flags for Qwen3.5-9B on vLLM/SGLang, and the exact thinking-off parameter on DeepInfra and Gemini.
- Choice of Python HTTP client and plotting library.
- Exact sampling interval and API for Windows GPU memory counters.
- Exact warm-up and window sizes, within the minimums in §6.3.
- Whether the GPU box's engines run from Docker images or pip installs (versions recorded either way).

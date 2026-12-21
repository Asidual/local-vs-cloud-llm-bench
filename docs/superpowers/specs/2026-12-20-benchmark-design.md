# Local vs cloud LLM bench: design

_Status: draft by the agent (2026-12-20), for the author's review. The calls the agent made on its own are listed at the end._

## 1. The question

A team of about 20 people wants a private chat assistant on an open 8B model (Llama 3.1 8B Instruct). Three ways to serve it:

1. **A laptop GPU it already owns** (llama.cpp or Ollama, RTX A3000 12 GB).
2. **A rented cloud GPU** running a production server (vLLM or SGLang).
3. **A hosted API** serving the same or a comparable model.

The repository answers with two numbers per setup, measured the same way:

- **Capacity:** how many users can chat at the same time while each still gets an interactive experience (the SLO, section 3).
- **Cost per 1M output tokens** at that capacity, with every input of the cost written down and dated.

From those, a short decision guide: which setup wins for one user, for a small team, under heavy traffic, and when data must not leave the building.

## 2. Why this shape (what a reviewer should see)

The project is a portfolio piece. A recruiter or interviewer has a minute, then maybe ten. In that order they should find:

| Time | What they see | Where |
|---|---|---|
| 10 s | A one-sentence answer and one chart: users served within the SLO against cost per 1M tokens, one point per setup | top of the README |
| 1 min | The results table and what the numbers mean, with their limits stated | README, `results/<milestone>/report.md` |
| 10 min | How it is measured (TTFT, TPOT, goodput under an SLO, repeats and intervals), the raw run files behind every number, the commands to re-run it | `docs/`, `results/`, `src/llmbench/` |
| Interview | The reasoning: why batching raises throughput and lowers per-user speed, why Q8 is slower than Q4 on a memory-bound decode, what the KV cache costs, where a laptop stops and a GPU server starts | the reports and this spec |

What it demonstrates: inference serving (continuous batching, KV cache, quantization, prefill against decode), honest measurement (fixed inputs, repeats, intervals, no number without its run file), cost reasoning, and reproducibility (pinned and hashed assets, commands in the docs).

## 3. Measurements

Already built (M1 first runs, `llmbench`): TTFT, TPOT, inter-token latency, output throughput and peak VRAM per concurrency level, one OpenAI-compatible streaming client for every server, a fixed 16-prompt set hashed into every run file.

**The SLO (agent's call, section 9):** a chat user is served if

- time to first token p95 ≤ **1,000 ms**, and
- their decode speed p50 ≥ **10 tokens/s** (TPOT p50 ≤ 100 ms; comfortable reading speed is about 5–8 tokens/s), and
- no request fails.

**Capacity** of a setup is the largest tested concurrency that meets the SLO in every repeat. Concurrency sweep: 1, 2, 4, 8, 12, 16, 24, 32 (then higher on cloud GPUs). Each level is run 3 times; tables show the median of the repeats and their range.

**How users arrive** (decided by the author on 2026-12-21, after M1 T5): in the main runs a level's users start spread evenly over 5 seconds (`--arrival ramp --ramp-s 5`), as people do; then each runs closed-loop. Capacity comes from these runs. All users starting at the same instant (`--arrival burst`) is measured apart, as the worst case, and reported in its own rows labelled "(burst)": in the first runs that burst alone decided TTFT p95 at 32 users. The ramp counts in a level's wall time, so total throughput at high concurrency is slightly understated.

**Energy (laptop):** GPU power draw sampled with `nvidia-smi` during each level gives joules per output token; with an electricity price this enters the local cost. Clocks and temperature are recorded too, to catch thermal throttling on a laptop.

**Cost per 1M output tokens:**

- Laptop: hardware amortisation (purchase price over an assumed life and duty cycle) plus electricity, both stated as inputs.
- Rented GPU: hourly price / output tokens per hour at capacity, plus start-up time.
- API: the provider's published price per 1M input and output tokens, on the same token mix.

Every price is written with its source and date in the report, and the chart says "prices of <date>".

**Quality (M2):** a quantized model is only cheaper if it is still good enough. A fixed evaluation set scored on each quantization (and later on the cloud setups) shows what Q4 and Q8 lose against the reference.

## 4. Milestones

| Milestone | Output | Cost |
|---|---|---|
| **M1 Local capacity** (laptop) | Repeats, concurrency sweep, SLO capacity, energy, charts; report `results/2026-12-m1-rtx-a3000/report.md`; README headline for the laptop | none |
| **M2 Quality after quantization** | Fixed evaluation set, scores for an FP16 reference (on the rented GPU or a hosted endpoint), Q8_0, Q4_K_M | none, or a few cents |
| **M3 Cloud** | vLLM and SGLang on one rented GPU, 2–3 hosted APIs; same client, same prompts; cost per 1M tokens for every setup | a budget the author sets before any rental or key |
| **M4 Showcase** | Decision guide, the headline chart, a static results page on GitHub Pages built from the committed run files (no external scripts), optionally a 2-minute video | none |

M1 is fully local and free, and produces the first complete chart row. M3 is the only milestone that spends money, and it starts only after the author approves the budget and the providers.

## 5. Non-goals

- Training or fine-tuning (another repository, `small-beats-large`, covers it).
- A model leaderboard: one model family, served several ways, is the point.
- Running containers locally: Docker is used only on rented Linux GPUs.
- A live hosted demo.

## 6. Constraints

- Hard rules in `CLAUDE.md` (public repository, commits and pushes only with the author's OK, downloads only through the manifest after the author's OK, no Docker locally, English repository content).
- No secrets in the repository: API keys come from environment variables; run files record the variable's name, never its value.
- Every published number has its run file committed next to its report.

## 7. Risks

| Risk | Mitigation |
|---|---|
| Laptop thermals and power plans change the numbers | Record power, clocks and temperature; mains power only; note the Windows power plan; repeats show the spread |
| One prompt mix does not represent every team | Stated as a limit; a long-context (RAG-shaped) mix is an option for M1 or M2 |
| Hosted APIs are not the same model or quantization | Name exactly what each API serves; compare quality in M2, not just speed |
| Prices change | Every price dated and sourced; the cost model is a small function of stated inputs, so the chart can be redrawn |
| Network latency to an API is part of what a user sees | Reported as measured from this laptop, with the location stated |

## 8. Testing

Unit tests without models (pytest, CI on every push): metrics, SSE parsing, config, assets, SLO and capacity rules, cost model, charts from hand-made run files. Integration is the real run, recorded in the report with its commit.

## 9. Calls made by the agent (for the author to check)

1. **The framing:** "20-person team, self-host or API", answered by capacity within an SLO and cost per 1M tokens. Other options were a pure speed comparison (less useful to a decision-maker) or a single-user latency study (too narrow).
2. **The SLO:** TTFT p95 ≤ 1 s, decode p50 ≥ 10 tokens/s, no failures. Common in serving write-ups, easy to explain; the thresholds are a parameter, so other SLOs can be drawn from the same runs.
3. **Capacity rule:** the SLO must hold in every one of 3 repeats.
4. **Milestones renamed** from "phases" to M1–M4, like `offline-voice-agent`; the first runs become the start of M1.
5. **Showcase as a static page** on GitHub Pages built from committed run files, no external scripts, after M3.
6. **Licence:** none chosen yet (the author's call; `offline-voice-agent` uses MIT).

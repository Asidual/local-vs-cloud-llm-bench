# CLAUDE.md

Guidance for coding agents (and humans) working in this repository. Read it at the start of every session and keep it current.

## What this project is

A public, reproducible benchmark that answers one question with numbers: **when does running a model yourself beat calling an API?**
It compares the same open-weight model across three placements:

- local on an AMD APU (llama.cpp at several quantizations, and Ollama, via Vulkan);
- self-hosted on a rented NVIDIA GPU (vLLM and SGLang);
- hosted APIs of comparable size and quality.

It is part of a portfolio whose common thread is: *pick the smallest model that passes the evals, put it where it belongs (on-device or cloud), and prove it with numbers.*
Sibling projects (developed in parallel, may be reused later, never waited on): `ai-act-navigator` (agentic RAG on EU regulation) and `small-beats-large` (distillation).

## Hard rules

- **No employer or client material.** Never use code, data, prompts, model names or details from the author's employer or past clients. Everything is built from scratch on public models and public data.
- **Honest numbers.** Every published number comes from a recorded run, and states its limits (hardware, versions, sample size, what was not measured).
- **Reproducibility.** Every run records software versions, launch flags, model file hashes and hardware. A result without that metadata is not published.
- **Spend only after checking prices.** Before any paid API call or GPU rental, check the current price on the provider's page and log it in `docs/inventory.md`. Indicative budget: 20–30 EUR per month across APIs and GPUs.
- **Commit and push only when the author agrees.** Never commit or push on your own initiative.
- **No Docker on the dev machine.** Never start Docker Desktop or run containers locally; local backends run natively. Dockerfiles may be written for the rented GPU or CI and run only there.
- **Secrets stay out of git.** API keys live in a local `.env` (git-ignored); only `.env.example` is committed.

## Language

- Repository content (code, comments, docs, commit messages): **English**.
- Conversation with the author: **Italian**.

## Commit convention

[Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/): `<type>(<optional scope>): <imperative summary>`, summary under 72 characters, body explains *why* when it is not obvious.

| Type | Use it for |
|---|---|
| `feat` | New capability (a new backend, a new metric, a new chart) |
| `fix` | Bug fix |
| `bench` | New or updated measured results (raw data, tables, charts produced by a run) |
| `docs` | Documentation only (README, specs, plans, inventory) |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `perf` | Change that makes the harness itself faster or lighter |
| `test` | Adding or fixing tests |
| `build` | Dependencies, packaging, Docker images |
| `ci` | CI configuration |
| `chore` | Maintenance that fits nothing above |

Suggested scopes: `llamacpp`, `ollama`, `vllm`, `sglang`, `api`, `eval`, `cost`, `report`, `harness`.
Examples: `feat(vllm): add concurrency sweep runner`, `bench(llamacpp): Q4_K_M and Q8_0 on Radeon 8050S`, `docs(inventory): log Qwen GGUF downloads`.
Breaking changes use `!` after the type (`feat!: ...`) and a `BREAKING CHANGE:` footer.
Commits written with a coding agent end with the agent's `Co-Authored-By:` trailer.

## Documentation that must stay current

Update these **in the same change** that makes them stale:

| File | Keep in it |
|---|---|
| `docs/inventory.md` | Every tool installed, model downloaded, dataset fetched, cloud account or service used, and every euro spent: name, version, source URL, size, local path, checksum when relevant, date. It is the checklist for moving the project to another PC. |
| `README.md` | Problem, method, results, choices and trade-offs, where it breaks, costs, how to run it, use of coding agents, next steps. Results only from recorded runs. |
| `docs/superpowers/specs/` | Approved design documents. |
| `docs/superpowers/plans/` | Implementation plans. |
| `CLAUDE.md` (this file) | Rules, conventions, and the **Status** section below. |

## Workflow

Design first: brainstorm → design doc in `docs/superpowers/specs/YYYY-MM-DD-<topic>-design.md` → author approval → plan in `docs/superpowers/plans/` → implement.
Aim to publish first numbers early, then deepen.

## Status

_Update at every milestone. This is the portable record of where the project stands (agent memory does not travel with the repo)._

- **2026-12-24** — Branch `m1-harness` committed and pushed: M1 plan tasks 1–9 done (package `bench/`, local configs, tests, report). Not done: task 10 (measuring runs) and the check of Ollama with a Vulkan backend. `main` carries a different harness for the same milestone (`src/llmbench/`), with results; the author has still to choose which one to keep.
- **2026-12-02** — Planning. Design doc drafted at `docs/superpowers/specs/2026-12-02-local-vs-cloud-bench-design.md` (approach A: one measurement client for all backends), **approved by the author on 2026-12-02**. M1 plan written (`docs/superpowers/plans/2026-12-02-m1-harness-and-local-numbers.md`, 11 tasks), awaiting author review; one plan per milestone (M1 local, M2 APIs, M3 GPU, M4 MoE). GPU sessions: the author rents Vast.ai and gives the agent SSH access; 5 EUR cap per session proposed.
  Decided so far: published local numbers come from the dev machine (`dev-apu` in `docs/inventory.md`); models: Qwen3.5-9B first (Granite-4.2-8B as backup/control), then Qwen3.6-35B-A3B as the MoE follow-up; proprietary reference: Gemini Flash-Lite on the Gemini API free tier (free-tier rate limits are only visible in AI Studio; for EEA users Google's terms apply paid-service data handling to unpaid quota too — re-check before use); proposed workload is question answering over a provided text (~2k-token context, short auto-graded answers).
  Throwaway smoke test done (not a published result): llama.cpp b12924 Vulkan + Qwen3.5-9B Q4_K_M on the 8050S runs fully on the GPU, ~690 tok/s prompt processing (2048 tokens), ~34 tok/s generation, flat at 2k depth; thinking disabled via `chat_template_kwargs`. Lessons for the design: llama.cpp prompt caching makes repeated prompts near-instant (TTFT 0.11 s), so runs must use unique prompts or `cache_prompt: false`; flash attention is auto-disabled for this architecture on Vulkan ("FA over K/V rows not supported"); with 4 concurrent ~1.3k-token prompts TTFT grows to 7–10 s because prefill dominates.

# CLAUDE.md — local-vs-cloud-llm-bench

Guidance for coding agents (and humans) working in this repository. Keep it current: if a rule or command changes, update this file in the same commit.

## What this is

A reproducible benchmark that answers: should a small team self-host an open 8B model (laptop GPU, rented GPU) or call an API? Answered by capacity within a chat SLO and cost per 1M tokens, measured with one client (`llmbench`) against every OpenAI-compatible server. Portfolio project, public repository.

- Design spec: `docs/superpowers/specs/2026-12-20-benchmark-design.md`
- Plans (one per milestone): `docs/superpowers/plans/`
- Current state: `docs/STATUS.md`

## Hard rules

- **The repository is public.** Visibility is the author's call: never change it. Never commit secrets, API keys or private notes.
- **Commit only after the author's OK; never push without an explicit OK.** Never merge a pull request without an explicit OK.
- **Downloads** go only through `uv run llmbench fetch` + `models/manifest.toml`, after asking the author (file names, sources, sizes). Pin every source to a release tag or a commit.
- **Money:** nothing that costs money (GPU rental, API keys with billing) without the author's approval of the provider and the budget, given in chat for that milestone.
- **No Docker on the author's machine:** never start Docker Desktop or containers locally; everything runs natively (uv + native binaries). Container files are allowed only for rented Linux GPUs.
- **Every published number has its run file** committed next to its report (`results/<milestone>/runs/`), and a run used for a published number comes from committed code (`git.dirty` false).
- **Servers you start, you stop:** llama-server and the benchmark's Ollama instance (port 11435). Never stop the author's own Ollama app (port 11434) or other processes.
- Repository content is in **English**. The author is addressed in Italian.

## Keep the docs current (portability)

The project must be reproducible on another PC from the docs alone. In the same commit as the change:

| When you… | Update |
|---|---|
| download or add a model, binary or dataset | `models/manifest.toml` and `docs/ASSETS.md` |
| add a setup step, dependency, driver or environment requirement | `docs/SETUP.md` |
| finish a task or milestone, or change direction | `docs/STATUS.md` (done / in progress / next / open questions) |
| publish numbers | `results/<milestone>/report.md` + its run files, then the README table |
| change a convention or command | this file |

## Commits — Conventional Commits

`<type>(<optional scope>): <imperative summary>`, summary ≤ 72 characters, English, lower case after the colon. Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs` (`docs(results)` for measurement write-ups), `build` (dependencies, packaging, manifest), `ci`, `chore`. Body: why, not what. End with the `Co-Authored-By` line when an agent wrote the change.

## Workflow

Every change follows the same loop, recorded in `docs/superpowers/`: a written design approved by the author, an implementation plan, tests written first, an independent review, a measurement before any claim. One branch per milestone or feature, merged through a pull request.

## Commands

Toolchain: Windows 11, uv, Python 3.12, NVIDIA driver with CUDA 13 support (see `docs/SETUP.md`).

```powershell
uv sync                                   # install dependencies
uv run pytest -q                          # unit tests (no models, no GPU)
uv run llmbench fetch --check             # are the assets on disk the pinned ones?
uv run llmbench fetch [--only NAME]       # download assets (ask the author first)
Copy-Item targets.example.toml targets.toml   # local copy, git-ignored
uv run llmbench check --target NAME       # is the server up and serving the model?
uv run llmbench run --target NAME [--repeats 3] [--arrival ramp|burst] [--ramp-s 5] [--concurrency 1,2,4,8,12,16,24,32] [--max-tokens 256] [--out results/raw]
uv run llmbench report (Get-ChildItem results\raw\*.json | ForEach-Object FullName) [--out table.md]
uv run llmbench capacity (Get-ChildItem results\raw\*.json | ForEach-Object FullName) [--slo slo.toml] [--out capacity.md]
uv run llmbench charts (Get-ChildItem results\raw\*.json | ForEach-Object FullName) --out results\<milestone>\charts
# report also takes --by-prompt-size (TTFT split by short / medium / long prompts)
```

Starting the servers (exact commands per target in `targets.example.toml`, background in `docs/SETUP.md`): `bin\llama-server.exe ... --port 8080` for llama.cpp; a second Ollama on port 11435 (`$env:OLLAMA_HOST="127.0.0.1:11435"`, then `ollama serve`) for Ollama.

## Layout

- `src/llmbench/`: `client.py` (streaming OpenAI-compatible client), `metrics.py` (per-request record, percentiles, level summary), `runner.py` (closed-loop levels, run file), `prompts.py` (fixed prompt set), `gpu.py` (nvidia-smi sampling: memory, power, clocks, temperature), `report.py` (tables, repeats grouped, comparability warnings), `capacity.py` (pass / fail against `slo.toml`, capacity per setup), `charts.py` (hand-built SVG charts), `assets.py` (manifest downloads), `config.py` (targets file), `cli.py`.
- `slo.toml` (committed): the chat SLO used by `llmbench capacity`.
- `tests/`: pytest, no network, no GPU (HTTP mocked).
- `models/manifest.toml` (committed), `models/*` and `bin/` (downloaded, ignored), `downloads/` (archives and logs, ignored).
- `results/raw/` (ignored), `results/<yyyy-mm>-<milestone>-<machine>/` (published: `report.md`, `table.md`, `runs/`).
- `docs/`: `STATUS.md`, `SETUP.md`, `ASSETS.md`, `superpowers/specs/`, `superpowers/plans/`.

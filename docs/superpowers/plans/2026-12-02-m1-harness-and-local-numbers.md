# M1 — Harness and first local numbers — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the measurement harness (approach A) and publish the first measured numbers for Qwen3.5-9B on the local APU: llama.cpp Q4_K_M / Q8_0 / BF16 and Ollama Q4_K_M, with quality, latency, throughput and peak memory, in a README v0.1.

**Architecture:** A Python package `bench` with one async streaming client for any OpenAI-compatible endpoint, a closed-loop load generator, HotpotQA-based quality and performance workloads, Windows GPU-memory sampling, run metadata capture, and a report step that turns `results/` into tables and charts. Each configuration is a YAML file; a runner launches (or attaches to) the engine, runs the quality eval then the performance sweep, and writes `results/<run-id>/`.

**Tech Stack:** Python 3.12 (uv), httpx, PyYAML, numpy, pyarrow, huggingface_hub, matplotlib, psutil, pywin32 (Windows only), pytest + pytest-asyncio; llama.cpp b12924 Vulkan; Ollama 0.40.16.

**Spec:** `docs/superpowers/specs/2026-12-02-local-vs-cloud-bench-design.md` (approved 2026-12-02). Read §5–§7, §10, §11 before starting. Later milestones (M2 APIs, M3 GPU, M4 MoE) get their own plans; this plan must not close doors for them: everything backend-specific lives in configs, not in code.

## Global Constraints

- Repository content in English; Conventional Commits per `CLAUDE.md` (`feat`, `fix`, `bench`, `docs`, `test`, `build`, `chore`, …); commits end with the agent's `Co-Authored-By:` trailer.
- **Commit only with the author's agreement.** Ask once at execution start whether the per-task commits in this plan are pre-approved; if not, stop at each commit step and ask. Never push without asking.
- No Docker on this machine; engines run natively.
- Every download (models, dataset, tools, Python deps are covered by `uv.lock`) is logged in `docs/inventory.md` in the same commit, with source URL, revision, size, sha256, local path, date.
- Model weights in `models/`, binaries in `bin/`, dataset files in `data/` — all git-ignored.
- Model: Qwen3.5-9B GGUF from `unsloth/Qwen3.5-9B-GGUF`, revision `3885219b6810b007914f3a7950a8d1b469d598a5`. Hashes: Q4_K_M `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8`, Q8_0 `809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4`, BF16 `daebe40eeea7057c1cdf35ac56d13f507d8bf12171bbb7a6b6b0d3f05439159a`.
- Dataset: `hotpotqa/hotpot_qa`, config `distractor`, file `distractor/validation-00000-of-00001.parquet`, revision `1908d6afbbead072334abe2965f91bd2709910ab`, CC BY-SA 4.0; never committed.
- Quality set: 500 items, seed `20261202`; temperature 0; `max_tokens` 64; thinking disabled.
- Performance: concurrency levels 1, 8, 32; 3 repetitions; warm-up `max(4, N)` requests; measured `max(50, 4N)` requests; output forced to 256 tokens where the backend supports it; every prompt unique; prefix cache disabled where possible.
- Pass bar: F1 within 2.0 points of the BF16 reference and paired-bootstrap 95% CI lower bound of the difference above −3.0. Bootstrap: 10,000 resamples, seed `20261202`.
- Length filter *(builder's call, recorded in README limits)*: only items whose rendered user prompt is ≤ 7,000 characters are eligible for either set, so every request fits a 3,072-token slot.
- llama-server launched once per config with `-ngl 99 -np 32 -c 98304` (3,072 tokens per slot) and default batch sizes; values recorded in metadata.

## Review Focus

1. **Thinking leaks through** (backend ignores the thinking-off flag): the client records reasoning content; a quality or perf run aborts with a clear error if more than 1% of requests carry reasoning text or `<think>` in content. Test in Task 4 and Task 7.
2. **Server errors, 429s and timeouts mid-sweep:** recorded per request, the sweep continues, a level with > 1% errors is flagged in the summary. Test in Task 5.
3. **Stream without `usage`:** TPOT falls back to content-chunk count and the record is flagged `usage_missing`; the report marks such rows. Test in Task 4.
4. **Engine never becomes healthy / crashes:** runner kills the process tree, writes no `summary.json`, and exits non-zero; an incomplete run directory is never picked up by the report. Test in Task 7.
5. **Duplicate prompts or cache hits:** every perf prompt across a whole run is unique; the test asserts uniqueness over all requests of a sweep. Test in Task 3.

---

## File structure

```
pyproject.toml, uv.lock, .python-version (3.12), .env.example
bench/__init__.py
bench/config.py      BackendConfig + load_config()
bench/scoring.py     normalization, EM/F1, bootstrap, paired bootstrap, pass bar
bench/dataset.py     fetch pinned parquet, sample ID files, render prompts
bench/client.py      async SSE streaming client -> RequestRecord
bench/metrics.py     per-request metrics, percentiles, level summaries
bench/loadgen.py     closed-loop runner (warm-up + measured window)
bench/memory.py      Windows GPU adapter memory sampler + null sampler
bench/meta.py        run metadata (versions, hashes, hardware, power)
bench/engine.py      launch/attach engine, health check, teardown
bench/runner.py      one config -> results/<run-id>/
bench/report.py      results/ -> reports/ tables + charts
bench/cli.py         `bench fetch-data | run | report`
configs/local-llamacpp-q4.yaml, -q8.yaml, -bf16.yaml, local-ollama-q4.yaml
configs/eval/hotpotqa_quality_ids.txt, hotpotqa_perf_ids.txt
scripts/local/download-models.ps1, ollama-import.ps1, Modelfile.qwen3.5-9b-q4
tests/ (one test file per module, plus tests/fake_server.py)
results/, reports/
```

---

### Task 1: Project scaffold and configuration

**Files:**
- Create: `pyproject.toml`, `.python-version`, `.env.example`, `bench/__init__.py`, `bench/config.py`, `tests/test_config.py`, `configs/local-llamacpp-q4.yaml`
- Modify: `.gitignore` (add `data/`, `results/**/_incomplete*`)

**Interfaces:**
- Produces:
  - `BackendConfig` (frozen dataclass): `id: str`, `placement: Literal["local","gpu","api"]`, `engine: str`, `base_url: str`, `model: str`, `api_key_env: str | None`, `launch: list[str] | None`, `launch_env: dict[str,str]`, `health_url: str | None`, `model_file: str | None`, `extra_body: dict`, `perf_extra_body: dict`, `concurrency: list[int]`, `repetitions: int`, `quality_concurrency: int`, `memory_sampler: Literal["windows_gpu","none"]`, `version_cmd: list[str] | None`.
  - `load_config(path: str | Path) -> BackendConfig` — validates required keys, fills defaults (`concurrency=[1,8,32]`, `repetitions=3`, `quality_concurrency=1`, `extra_body={}`, `perf_extra_body={}`, `memory_sampler="none"`), raises `ValueError` naming the missing/invalid key.

- [ ] **Step 1:** `uv init --package --no-readme`-equivalent: write `pyproject.toml` (name `bench`, `requires-python = ">=3.12"`, deps listed in Tech Stack, `pywin32; sys_platform == 'win32'`, dev group pytest + pytest-asyncio, script `bench = "bench.cli:main"`), `.python-version` = `3.12`; run `uv sync`. Expected: `.venv` created, `uv.lock` written.
- [ ] **Step 2: Write failing tests** in `tests/test_config.py`:
  - `test_load_minimal_config_fills_defaults` — YAML with only `id, placement, engine, base_url, model` → `concurrency == [1, 8, 32]`, `repetitions == 3`, `quality_concurrency == 1`, `extra_body == {}`.
  - `test_missing_required_key_names_it` — no `base_url` → `ValueError` whose message contains `"base_url"`.
  - `test_invalid_placement_rejected` — `placement: moon` → `ValueError`.
  - `test_repo_config_q4_loads` — `load_config("configs/local-llamacpp-q4.yaml").extra_body["chat_template_kwargs"] == {"enable_thinking": False}` and `extra_body["cache_prompt"] is False`.
- [ ] **Step 3:** Run `uv run pytest tests/test_config.py -v` → FAIL (module missing).
- [ ] **Step 4:** Implement `bench/config.py` and write `configs/local-llamacpp-q4.yaml`: `launch` = `bin/llama.cpp/b12924-vulkan/llama-server.exe -m models/qwen3.5-9b/Qwen3.5-9B-Q4_K_M.gguf -ngl 99 -np 32 -c 98304 --host 127.0.0.1 --port 8081`, `health_url: http://127.0.0.1:8081/health`, `base_url: http://127.0.0.1:8081/v1`, `extra_body: {chat_template_kwargs: {enable_thinking: false}, cache_prompt: false}`, `perf_extra_body: {ignore_eos: true}`, `memory_sampler: windows_gpu`, `version_cmd: [bin/llama.cpp/b12924-vulkan/llama-server.exe, --version]`. `.env.example` lists `DEEPINFRA_API_KEY=` and `GEMINI_API_KEY=` (used in M2).
- [ ] **Step 5:** Run tests → PASS.
- [ ] **Step 6: Commit** `build: scaffold bench package with config loader`.

### Task 2: Scoring and statistics

**Files:** Create `bench/scoring.py`, `tests/test_scoring.py`

**Interfaces:**
- Produces:
  - `normalize_answer(s: str) -> str` — lowercase, remove punctuation, remove articles `a|an|the`, collapse whitespace (SQuAD/HotpotQA official).
  - `clean_prediction(raw: str) -> str` — first non-empty line, strip surrounding quotes and a trailing period.
  - `exact_match(pred: str, gold: str) -> float`; `f1_score(pred: str, gold: str) -> float` — HotpotQA official rule: if either normalized side is in `{"yes","no","noanswer"}` and they differ → 0.0.
  - `bootstrap_ci(values: Sequence[float], n: int = 10_000, seed: int = 20261202) -> tuple[float, float, float]` (mean, low, high; percentile 2.5/97.5).
  - `paired_bootstrap_diff(a: Sequence[float], b: Sequence[float], n=10_000, seed=20261202) -> tuple[float, float, float]` — mean of `a - b` with CI; raises `ValueError` if lengths differ.
  - `passes_bar(diff_mean: float, diff_ci_low: float) -> bool` — `diff_mean >= -2.0 and diff_ci_low > -3.0`.

- [ ] **Step 1: Write failing tests:**
  - `test_normalize_removes_articles_and_punct`: `normalize_answer("The  Eiffel Tower!") == "eiffel tower"`.
  - `test_clean_prediction`: `clean_prediction('"Mirela Osk."\nBecause…') == "Mirela Osk"`.
  - `test_em_f1_basic`: EM("eiffel tower","The Eiffel Tower") == 1.0; F1("Eiffel","Eiffel Tower") ≈ 0.6667.
  - `test_f1_yes_no_mismatch_is_zero`: `f1_score("yes", "no") == 0.0` and `f1_score("yes it is", "yes") > 0`.
  - `test_bootstrap_ci_contains_mean_and_is_deterministic`: two calls equal; `low <= mean <= high`.
  - `test_paired_diff_identical_is_zero`: `paired_bootstrap_diff(x, x) == (0.0, 0.0, 0.0)`.
  - `test_paired_diff_length_mismatch_raises`.
  - `test_pass_bar`: `passes_bar(-1.9, -2.9)` True; `passes_bar(-2.1, -2.5)` False; `passes_bar(-1.0, -3.0)` False.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement (numpy RNG `default_rng(seed)`, resample indices). **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat(eval): add HotpotQA scoring and bootstrap statistics`.

### Task 3: Dataset, sampling and prompts

**Files:** Create `bench/dataset.py`, `tests/test_dataset.py`, `configs/eval/hotpotqa_quality_ids.txt`, `configs/eval/hotpotqa_perf_ids.txt`; Modify `docs/inventory.md` (Datasets table).

**Interfaces:**
- Produces:
  - `Item` dataclass: `id: str`, `question: str`, `answer: str`, `titles: list[str]`, `paragraphs: list[list[str]]`.
  - `fetch_dataset(data_dir: Path = Path("data")) -> Path` — `huggingface_hub.hf_hub_download(repo_id="hotpotqa/hotpot_qa", repo_type="dataset", filename="distractor/validation-00000-of-00001.parquet", revision=<pinned>, local_dir=data_dir)`; returns path; prints sha256.
  - `load_items(parquet: Path) -> dict[str, Item]`.
  - `render_user_prompt(item: Item) -> str` and constants `QA_SYSTEM_PROMPT`, `PERF_SYSTEM_PROMPT` (exact text below).
  - `sample_ids(items: dict[str, Item], n_quality: int = 500, n_perf: int = 400, seed: int = 20261202, max_chars: int = 7000) -> tuple[list[str], list[str]]` — filter by `len(render_user_prompt(item)) <= max_chars`, sort IDs, shuffle with seed, first `n_quality` → quality, next `n_perf` → perf (disjoint).
  - `qa_messages(item) -> list[dict]`; `perf_messages(item, request_uid: str) -> list[dict]` — user content starts with `f"Request id: {request_uid}\n\n"`.
  - `new_request_uid() -> str` (uuid4 hex; used by the load generator and runner).
- Exact copy:
  - `QA_SYSTEM_PROMPT = "Answer the question using only the paragraphs provided. Reply with a short phrase copied from the text, or with yes or no for yes/no questions. Do not explain."`
  - `PERF_SYSTEM_PROMPT = "Answer the question using only the paragraphs provided. Explain your reasoning in detail, quoting the relevant sentences."`
  - User prompt: for each paragraph `f"## {title}\n{''.join(sentences)}"` joined by blank lines, then `f"\n\nQuestion: {question}"`.

- [ ] **Step 1: Write failing tests** with a 6-item in-memory fixture (no network):
  - `test_render_prompt_contains_titles_and_question`.
  - `test_sample_ids_disjoint_deterministic_and_filtered` — two calls equal; sets disjoint; an item longer than `max_chars` never appears.
  - `test_perf_prompts_unique_across_sweep` — 3 reps × (54 + 58 + 160) request UIDs from `new_request_uid()` over a 2-item pool → all rendered user messages distinct (Review Focus 5).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Real fetch: `uv run bench fetch-data` (CLI stub calling `fetch_dataset` + `sample_ids`, writing the two ID files one ID per line). Expected: parquet in `data/`, 500 and 400 lines in the ID files. Log the parquet's URL, revision, size, sha256, license in `docs/inventory.md` → Datasets.
- [ ] **Step 6: Commit** `feat(eval): add pinned HotpotQA loader, sampled ID lists and prompts`.

### Task 4: Streaming client and per-request metrics

**Files:** Create `bench/client.py`, `bench/metrics.py`, `tests/test_client.py`, `tests/test_metrics.py`

**Interfaces:**
- Produces:
  - `RequestRecord` dataclass: `request_uid: str`, `item_id: str`, `phase: Literal["quality","perf"]`, `concurrency: int`, `repetition: int`, `index: int`, `warmup: bool`, `t_send: float` (perf_counter), `chunk_times: list[float]` (seconds after `t_send`, content chunks only), `content: str`, `reasoning_chars: int`, `prompt_tokens: int | None`, `completion_tokens: int | None`, `usage_missing: bool`, `finish_reason: str | None`, `status: int | None`, `error: str | None`, `t_end: float`. Method `to_json() -> dict`.
  - `async stream_chat(client: httpx.AsyncClient, cfg: BackendConfig, messages: list[dict], max_tokens: int, extra: dict, record: RequestRecord) -> RequestRecord` — POST `{base_url}/chat/completions` with `model`, `messages`, `stream: True`, `stream_options: {"include_usage": True}`, `temperature: 0`, `max_tokens`, merged `cfg.extra_body` then `extra`; Bearer key from `cfg.api_key_env` if set; parses SSE `data:` lines; counts `delta.reasoning_content` / `delta.reasoning` chars into `reasoning_chars`; never raises — HTTP/timeout errors go into `status`/`error`. Timeout 600 s.
  - `has_reasoning_leak(r: RequestRecord) -> bool` — `reasoning_chars > 0 or "<think>" in content`.
  - `request_metrics(r: RequestRecord) -> dict | None` — keys `ttft`, `e2e`, `tpot`, `itl: list[float]`, `output_tokens`; `None` if error or no content. TPOT = `(chunk_times[-1] - chunk_times[0]) / (completion_tokens - 1)`; if `usage_missing`, uses `len(chunk_times)` as token count.
  - `percentile(values, q) -> float` (numpy linear).

- [ ] **Step 1: Write failing tests:**
  - `test_stream_chat_parses_chunks_and_usage` — `httpx.MockTransport` returning SSE bytes: two content deltas, a usage chunk (`completion_tokens: 2`), `[DONE]` → `content == "ab"`, `completion_tokens == 2`, `len(chunk_times) == 2`, `usage_missing is False`.
  - `test_stream_chat_flags_missing_usage` (Review Focus 3).
  - `test_stream_chat_counts_reasoning` — delta with `reasoning_content: "hmm"` → `reasoning_chars == 3`, `has_reasoning_leak` True; content `"<think>x</think>y"` also True (Review Focus 1).
  - `test_stream_chat_http_error_recorded` — 429 → `status == 429`, `error` set, no exception.
  - `test_request_metrics_tpot` — synthetic record, chunk_times `[0.5, 0.6, 0.7, 0.8]`, `completion_tokens=4` → `ttft == 0.5`, `tpot == pytest.approx(0.1)`, `itl == approx([0.1,0.1,0.1])`.
  - `test_request_metrics_usage_missing_fallback` and `test_request_metrics_error_is_none`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat(harness): add streaming client and per-request metrics`.

### Task 5: Closed-loop load generator and level summaries

**Files:** Create `bench/loadgen.py`, `tests/test_loadgen.py`; Modify `bench/metrics.py`

**Interfaces:**
- Consumes: `stream_chat`, `RequestRecord`, `request_metrics`, `percentile`.
- Produces:
  - `async run_level(send: Callable[[int, bool], Awaitable[RequestRecord]], concurrency: int, n_warmup: int, n_measured: int) -> list[RequestRecord]` — a shared counter hands out indices `0 … n_warmup+n_measured-1` to `concurrency` workers; index `< n_warmup` → `warmup=True`; each worker sends its next request as soon as the previous returns.
  - `warmup_and_window(concurrency: int) -> tuple[int, int]` → `(max(4, N), max(50, 4N))`.
  - `summarize_level(records: list[RequestRecord]) -> dict` (in `metrics.py`), measured records only: `n`, `errors`, `error_rate`, `error_flag` (`error_rate > 0.01`), `ttft_p50/p95`, `tpot_p50/p95`, `itl_p50/p95`, `e2e_p50/p95`, `output_tokens_mean`, `output_tokens_min`, `window_s` = `max(t_end) - min(t_send)`, `output_tok_per_s` = sum completion tokens / `window_s`, `req_per_s`, `usage_missing_count`, `reasoning_leak_count`.
  - `aggregate_reps(level_summaries: list[dict]) -> dict` — for each numeric key: `median`, `min`, `max` across repetitions.

- [ ] **Step 1: Write failing tests** with a fake `send` that sleeps and returns synthetic records:
  - `test_run_level_counts_and_warmup_flags` — N=8 → 8 warm-up + 50 measured records, exactly the first 8 indices flagged.
  - `test_run_level_never_exceeds_concurrency` — fake tracks in-flight count; max observed == N.
  - `test_summarize_flags_errors_over_one_percent` — 2 errors in 100 → `error_flag` True, error records excluded from latency percentiles (Review Focus 2).
  - `test_throughput_window` — synthetic times → expected `output_tok_per_s`.
  - `test_aggregate_reps_median_min_max`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement (asyncio tasks + `asyncio.Lock` counter). **Step 4:** PASS.
- [ ] **Step 5: Commit** `feat(harness): add closed-loop load generator and level summaries`.

### Task 6: Memory sampler and run metadata

**Files:** Create `bench/memory.py`, `bench/meta.py`, `tests/test_memory.py`, `tests/test_meta.py`

**Interfaces:**
- Produces:
  - `class MemorySampler(Protocol)`: `start() -> None`, `stop() -> dict` returning `{"baseline_mb", "peak_mb", "peak_delta_mb", "samples", "interval_s", "source"}`.
  - `WindowsGpuSampler(interval_s: float = 0.25)` — `win32pdh` query on `\GPU Adapter Memory(*)\Dedicated Usage` and `\GPU Adapter Memory(*)\Shared Usage`, summed over instances, sampled in a background thread; `baseline_mb` = mean of samples during the 2 s before `start()` returns; also tracks peak RSS of a given process tree via `set_pid(pid)` using psutil (`peak_rss_mb`). `NullSampler` returns zeros with `source: "none"`.
  - `make_sampler(kind: str) -> MemorySampler`.
  - `collect_meta(cfg: BackendConfig, extra: dict) -> dict` — keys: `config` (dict), `harness_git_sha`, `harness_dirty`, `engine_version` (stdout of `cfg.version_cmd`, or `None`), `model_file`, `model_sha256` (cached in `models/.sha256-cache.json` keyed by path+size+mtime), `hardware` (CPU name, GPU name, GPU driver, RAM GB, OS build via CIM/`platform`), `power` (`powercfg /getactivescheme` text, `psutil.sensors_battery()` plugged flag), `python`, `bench_version`, `dataset_revision`, `timestamp_utc`, plus `extra`.

- [ ] **Step 1: Write failing tests:**
  - `test_null_sampler_shape`.
  - `test_windows_sampler_collects_at_least_2hz` — `@pytest.mark.skipif(sys.platform != "win32")`: run 2 s → `samples >= 8`, `peak_mb >= baseline_mb >= 0`.
  - `test_collect_meta_keys_and_hash_cache` — temp model file, fake `version_cmd` (`python -c "print('v1')"`) → `engine_version == "v1"`, `model_sha256` correct, second call reads the cache (monkeypatch `hashlib.sha256` to fail on second call).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS (on this Windows machine).
- [ ] **Step 5: Commit** `feat(harness): add Windows GPU memory sampler and run metadata`.

### Task 7: Engine lifecycle, runner and CLI

**Files:** Create `bench/engine.py`, `bench/runner.py`, `bench/cli.py`, `tests/fake_server.py`, `tests/test_runner.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `class Engine` context manager: `Engine(cfg, log_path: Path)`; on enter, if `cfg.launch`: start subprocess (env = os.environ + `launch_env`, stdout/stderr → `log_path`), poll `cfg.health_url` every 1 s until HTTP 200 (timeout 300 s) else kill process tree and raise `EngineStartError`; if no `launch`, just health-check. On exit, kill the process tree (psutil). Exposes `pid`.
  - `run_config(cfg_path: Path, out_root: Path = Path("results"), phases: set[str] = {"quality","perf"}, limit: int | None = None) -> Path` — run id `f"{cfg.id}__{utc:%Y%m%d-%H%M%S}"`; writes into `out_root/<run-id>/` : `meta.json`, `engine.log`, `quality.jsonl`, `quality_summary.json` (n, EM/F1 means with CI, `per_item: {item_id: {"em": float, "f1": float}}`), `perf.jsonl`, `perf_summary.json` (per concurrency: per-rep summaries + `aggregate_reps`), `memory.json` (per concurrency: sampler result), and finally `summary.json` (written last = run complete). Quality: `quality_concurrency` workers over the 500 quality IDs (`limit` truncates for smoke runs), `max_tokens=64`. Perf: for each N in `cfg.concurrency`, for each rep, `run_level` over the perf ID pool cycled with unique UIDs, `max_tokens=256`, `extra=cfg.perf_extra_body`; memory sampler started before the level, stopped after. Aborts with `ReasoningLeakError` if `reasoning_leak_count / n > 0.01` in either phase.
  - CLI: `bench fetch-data`, `bench run <config.yaml> [--phases quality,perf] [--limit N]`, `bench report`.
  - `tests/fake_server.py`: stdlib `http.server`-based OpenAI-compatible SSE server (`/health`, `/v1/chat/completions`), options via argv: `--delay`, `--tokens`, `--reasoning`, `--fail-start`.

- [ ] **Step 1: Write failing tests** (fake server launched through a temp YAML config whose `launch` is `[sys.executable, "tests/fake_server.py", ...]`):
  - `test_run_config_end_to_end_small` — `limit=5`, concurrency `[1, 2]`, repetitions 1, dataset fixture → run dir contains all files listed above, `summary.json` present, `perf_summary` has keys `"1"` and `"2"`.
  - `test_engine_start_failure_leaves_no_summary` — `--fail-start` → `EngineStartError`, no `summary.json`, process gone (Review Focus 4).
  - `test_reasoning_leak_aborts_run` — `--reasoning` → `ReasoningLeakError`, no `summary.json` (Review Focus 1).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. Dataset fixture: runner takes the items dict via a loader function that tests monkeypatch. **Step 4:** PASS.
- [ ] **Step 5: Commit** `feat(harness): add engine lifecycle, runner and CLI`.

### Task 8: Local backends — models, configs, behavior checks

**Files:** Create `configs/local-llamacpp-q8.yaml`, `configs/local-llamacpp-bf16.yaml`, `configs/local-ollama-q4.yaml`, `scripts/local/download-models.ps1`, `scripts/local/ollama-import.ps1`, `scripts/local/Modelfile.qwen3.5-9b-q4`; Modify `docs/inventory.md`

**Interfaces:**
- Consumes: `load_config`, `bench run`.
- Produces: four runnable configs with ids `local-llamacpp-q4`, `local-llamacpp-q8`, `local-llamacpp-bf16`, `local-ollama-q4`.

- [ ] **Step 1:** Write `download-models.ps1`: downloads Q8_0 and BF16 GGUF from the pinned revision into `models/qwen3.5-9b/`, verifies the sha256 values in Global Constraints, fails loudly on mismatch; skips files already present with the right hash. Run it (~27 GB total; ask the author before running, since it is a download). Log both files in `docs/inventory.md`.
- [ ] **Step 2:** Write the q8 and bf16 configs (copy of q4 with the model path and port 8082/8083).
- [ ] **Step 3: Verify llama-server behavior** with `bench run configs/local-llamacpp-q4.yaml --phases perf --limit 3` using a temporary config with `concurrency: [1]`, `repetitions: 1`: expected every perf record has `completion_tokens == 256` (ignore_eos honored) and `reasoning_chars == 0`. If `ignore_eos` is not honored through `/v1/chat/completions`, try `n_predict`/`min_tokens` in `perf_extra_body`; record the working field in the config with a comment.
- [ ] **Step 4: Ollama.** `Modelfile.qwen3.5-9b-q4` = `FROM ../../models/qwen3.5-9b/Qwen3.5-9B-Q4_K_M.gguf` (same file as llama.cpp) with no extra parameters; `ollama-import.ps1` runs `ollama create bench-qwen3.5-9b-q4 -f scripts/local/Modelfile.qwen3.5-9b-q4` against the bench server. Config `local-ollama-q4.yaml`: `launch: [ollama, serve]`, `launch_env: {OLLAMA_HOST: "127.0.0.1:11500", OLLAMA_NUM_PARALLEL: "32", OLLAMA_CONTEXT_LENGTH: "3072", OLLAMA_KEEP_ALIVE: "-1"}`, `base_url: http://127.0.0.1:11500/v1`, `health_url: http://127.0.0.1:11500/api/version`, `model: bench-qwen3.5-9b-q4`. Before runs, quit the Ollama tray app so only the bench server holds GPU memory (note it in the run log).
- [ ] **Step 5: Verify Ollama behavior:** run the same 3-request perf check. Expected `reasoning_chars == 0`; if thinking leaks, find Ollama 0.40's OpenAI-compatible switch (candidates: `"think": false`, `"reasoning_effort": "none"`) and put it in `extra_body`. Record whether output length can be forced; if not, leave `perf_extra_body` empty and note "Ollama: natural output length" for the README. Confirm from `engine.log` that Ollama uses the Vulkan backend and record its bundled llama.cpp version if printed.
- [ ] **Step 6:** Check each config's chat template applies the same system prompt (inspect one `quality.jsonl` answer per config by eye for sanity).
- [ ] **Step 7: Commit** `feat(llamacpp,ollama): add local configs, model download and Ollama import` (inventory updated in the same commit).

### Task 9: Report — tables and charts

**Files:** Create `bench/report.py`, `tests/test_report.py`; outputs `reports/results.md`, `reports/summary.csv`, `reports/*.png` + matching `.csv`

**Interfaces:**
- Consumes: run directory layout from Task 7, scoring functions from Task 2.
- Produces: `build_report(results_root=Path("results"), out=Path("reports"), reference_id="local-llamacpp-bf16") -> None`.
  - Picks the latest **complete** run (has `summary.json`) per config id; ignores incomplete runs.
  - `summary.csv`: one row per (config, concurrency) with the `aggregate_reps` medians and min/max for TTFT/TPOT/ITL/E2E p50/p95, `output_tok_per_s`, `req_per_s`, `peak_delta_mb`, error flag; plus quality columns (EM, F1 + CI, paired diff vs reference + CI, `passes_bar`).
  - `results.md`: one compact table (rows = configs; columns = F1 [CI], Δ F1 vs BF16 [CI], pass, TTFT p95 @1, TPOT p95 @1, output tok/s @1/@8/@32, peak memory), then a "Run metadata" table (engine version, model sha256 prefix, date), then footnotes for flags (`usage_missing`, natural output length, errors).
  - Charts: `ttft_p95_vs_concurrency.png`, `tpot_p95_vs_concurrency.png`, `throughput_vs_concurrency.png` (log2 x axis 1/8/32, min–max whiskers across reps), `quality_f1.png` (dot + CI per config, reference line at BF16 − 2.0). Each PNG has a sibling CSV with exactly the plotted values. Load the `dataviz` skill before writing the plotting code.

- [ ] **Step 1: Write failing tests** with two synthetic complete runs + one incomplete run under a temp `results/`:
  - `test_report_ignores_incomplete_runs`.
  - `test_report_picks_latest_complete_run_per_config`.
  - `test_summary_csv_has_one_row_per_config_and_level`.
  - `test_quality_diff_uses_paired_items_vs_reference` — diff computed on the intersection of item IDs; mismatched IDs raise a clear error.
  - `test_charts_written_with_csv_siblings`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5: Commit** `feat(report): add results table and charts`.

### Task 10: Measure M1 configurations

**Files:** `results/<run-id>/` ×4, `reports/*`

- [ ] **Step 1:** Pre-flight: machine on AC power, Windows power mode recorded, Ollama tray app closed, no other GPU-heavy app open; `uv run pytest` all green.
- [ ] **Step 2:** Run in order, each in the background with output to a log, one at a time: `bench run configs/local-llamacpp-bf16.yaml`, `…-q8.yaml`, `…-q4.yaml`, `local-ollama-q4.yaml`. Expected per run: `summary.json` present, no `error_flag`, `reasoning_leak_count == 0`. Expected duration: roughly 1–3 h per config (BF16 slowest); report progress to the author between configs.
- [ ] **Step 3:** `bench report` → `reports/results.md` and charts regenerated. Check by eye: Q4 TPOT < Q8 TPOT < BF16 TPOT at c=1; llama.cpp Q4 vs Ollama Q4 within the same order of magnitude; quality CI widths plausible (±2–4 F1 points at n=500). Investigate anything that contradicts these before publishing (superpowers:systematic-debugging).
- [ ] **Step 4:** Cross-check the client against `llama-bench` for Q4 at matched lengths (`-p 1536 -n 256`): client c=1 TPOT ≈ 1/tg rate within ~10%; record the comparison in `reports/validation.md`.
- [ ] **Step 5: Commit** `bench(llamacpp,ollama): first local results for Qwen3.5-9B on Radeon 8050S`.

### Task 11: README v0.1 and status

**Files:** Modify `README.md`, `CLAUDE.md` (Status), `docs/inventory.md` (final check)

- [ ] **Step 1:** Rewrite `README.md` in the spec's section order: problem; method (configs, workload, definitions incl. TPOT vs ITL, cache-busting, closed loop, n and repetitions, pass bar, length filter); results (the `results.md` table + the four charts, local only, clearly labelled "M1: local configurations only"); choices and trade-offs (approach A, same GGUF in Ollama, unsloth GGUF source, Vulkan, flash attention auto-disabled); where it breaks (everything observed, plus the §13 risks not yet tested); costs (M1 spent 0 EUR; cost model arrives with M2/M3); how to run it (uv sync, download script, fetch-data, run, report — exact commands); use of coding agents (what was delegated, how it was verified); next steps (M2 APIs, M3 GPU, M4 MoE). Every number in the README must come from `reports/`.
- [ ] **Step 2:** Update `CLAUDE.md` Status (M1 done, link to results) and verify `docs/inventory.md` lists every file in `models/` and `data/` with hashes (`Get-FileHash` each and compare).
- [ ] **Step 3: Commit** `docs: README v0.1 with first local numbers`. Ask the author before pushing.

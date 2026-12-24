# Inventory: tools, models, datasets, services and spend

Everything this project installs, downloads, rents or pays for is logged here, so the project can be rebuilt on another machine and its costs audited.
Rule: an entry is added **in the same change** that introduces the download or the spend (see `CLAUDE.md`).

## Machines

| Name | Role | CPU / GPU | Memory | OS | Notes |
|---|---|---|---|---|---|
| dev-apu | Development **and** published local runs (decided 2026-12-02) | AMD Ryzen AI MAX PRO 390 with Radeon 8050S (12 cores / 24 threads) | 64 GB installed; 47.8 GB visible to the OS; Vulkan device-local heap 31.7 GiB (budget 30.1 GiB) | Windows 11 Pro 10.0.26300 | Vulkan 1.4.320, AMD proprietary driver 2.0.359 (Windows driver 32.0.22018.1004). No Docker on this machine: local services run natively. |

## Tools

Tools already present on the dev machine before the project started are marked *pre-existing*. Versions as detected on 2026-12-02.

| Tool | Version | Source | Purpose here | Status |
|---|---|---|---|---|
| Python | 3.13.15 | python.org | Not used by the harness | pre-existing |
| Python (uv-managed) | CPython 3.12.14 | installed by uv (python-build-standalone) | Harness runtime (`.python-version` = 3.12) | pre-existing in the uv store |
| Python packages | pinned in `uv.lock` | PyPI via `uv sync` | Harness dependencies (httpx, PyYAML, numpy, pyarrow, huggingface_hub, matplotlib, psutil, pywin32, pytest) | installed 2026-12-02 into `.venv/` (git-ignored) |
| uv | 0.12.6 | winget `astral-sh.uv` | Python env and dependency management | pre-existing |
| Ollama | 0.40.16 | ollama.com | Local backend under test. Bench server runs separately on `127.0.0.1:11500` (`launch_env`); its bundled llama.cpp is `build 1 (6c01da627)` (Clang 18.1.8, from `engine.log`). **This install ships no Vulkan backend** (`lib/ollama/` holds CPU `ggml-cpu-*.dll` and `cuda_v12/` only, nothing for AMD): `engine.log` reports `inference compute id=cpu` and the model loads on host memory, so Ollama 0.40.16 ran CPU-only on this machine. The author plans to update to 0.40.19 (Vulkan backend); re-record the version, check `engine.log` for a Vulkan `inference compute` line and re-run `ollama-import.ps1` if the model is missing after the update | pre-existing |
| Docker Desktop | 29.7.2 | docker.com | Not used on this machine (Docker files may exist for the rented GPU / CI only) | pre-existing, unused |
| WSL 2 (Ubuntu) | — | Microsoft Store | Linux tooling (if needed) | pre-existing |
| Git | 2.55.0.windows.5 | git-scm.com | Version control | pre-existing |
| GitHub CLI | 2.106.0 | cli.github.com | Repo operations | pre-existing |
| llama.cpp (Windows, Vulkan) | build b12924, commit c7a9208f7 (`--version`: 1.1.0-dev) | https://github.com/ggml-org/llama.cpp/releases/download/b12924/llama-b12924-bin-win-vulkan-x64.zip (38.1 MB zip, sha256 `8fee8fd13bd7dea81a6a813c2dd99672fd8a92321fa07826dca0b67004cca945`, matches GitHub's published digest; MIT) | Local backend under test | installed 2026-12-02 in `bin/llama.cpp/b12924-vulkan/` (git-ignored). The repo's "latest" release `v1.1.0` has no binaries; `bNNNN` releases do. Sees `Vulkan0: AMD Radeon(TM) 8050S Graphics (48922 MiB)`. |

## Models

Models already in the local Ollama store before the project are not used by it and are not listed.
Chosen models (2026-12-02): Qwen3.5-9B (main dense), Granite-4.2-8B (backup/control), Qwen3.6-35B-A3B (MoE phase). All Apache-2.0. The author confirmed none of them is used at their employer; any new model needs the same check.

| Model | Format / quant | Source URL | Revision or tag | Size | SHA256 | Local path | Downloaded on |
|---|---|---|---|---|---|---|---|
| Qwen3.5-9B (base: `Qwen/Qwen3.5-9B`, Apache-2.0) | GGUF Q4_K_M, text only (no mmproj) | https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/Qwen3.5-9B-Q4_K_M.gguf | repo revision `3885219b6810b007914f3a7950a8d1b469d598a5` | 5,680,522,464 B | `03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8` (matches HF LFS hash) | `models/qwen3.5-9b/` (git-ignored) | 2026-12-02 |
| Qwen3.5-9B (same base) | GGUF Q8_0, text only | https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/Qwen3.5-9B-Q8_0.gguf | repo revision `3885219b6810b007914f3a7950a8d1b469d598a5` | 9,527,502,048 B | `809626574d0cb43d4becfa56169980da2bb448f2299270f7be443cb89d0a6ae4` (verified by `scripts/local/download-models.ps1`) | `models/qwen3.5-9b/` (git-ignored) | 2026-12-02 |
| Qwen3.5-9B (same base) | GGUF BF16, text only | https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/3885219b6810b007914f3a7950a8d1b469d598a5/Qwen3.5-9B-BF16.gguf | repo revision `3885219b6810b007914f3a7950a8d1b469d598a5` | 17,920,697,312 B | `daebe40eeea7057c1cdf35ac56d13f507d8bf12171bbb7a6b6b0d3f05439159a` (verified by `scripts/local/download-models.ps1`) | `models/qwen3.5-9b/` (git-ignored) | 2026-12-02 |
| `bench-qwen3.5-9b-q4` (Ollama model, ID `ddea16afe16a`, 5.7 GB) | Ollama import of the Q4_K_M GGUF above (`FROM` the same file, no parameters; created with `scripts/local/ollama-import.ps1`) | local file (no download) | Ollama 0.40.16 | `ollama create` copied the GGUF into the store (output "copying file sha256:03b7... 100%"; the blob file's mtime is the create time, 2026-12-02 17:04), so it consumed an extra 5.7 GB of disk next to the 5.7 GB original, plus two small manifest/config blobs (117 B and 484 B) | blob `sha256-03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8` (identical to the Q4_K_M file hash) | `~/.ollama/models/` (outside the repo) | 2026-12-02 |

## Datasets

The datasets are not redistributed by this repository: `data/` is git-ignored, only the sampled ID lists (`configs/eval/hotpotqa_*_ids.txt`) are committed. Re-fetch with `uv run bench fetch-data`.

| Dataset | Source URL | Revision | License | Size | Local path | Fetched on |
|---|---|---|---|---|---|---|
| HotpotQA, distractor setting, validation split (7,405 items; 5,946 pass the 7,000-character prompt filter), file `distractor/validation-00000-of-00001.parquet` | https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/1908d6afbbead072334abe2965f91bd2709910ab/distractor/validation-00000-of-00001.parquet | `1908d6afbbead072334abe2965f91bd2709910ab` | CC BY-SA 4.0 | 27,452,575 B; sha256 `c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6` | `data/distractor/validation-00000-of-00001.parquet` (git-ignored) | 2026-12-02 |

## Cloud services and accounts

| Service | Used for | Account notes (no secrets) | Price checked on | Price |
|---|---|---|---|---|

## Spend log

Indicative budget: 20–30 EUR per month. Prices are checked on the provider's page before spending.

| Date | Service | What | Quantity | Unit price | Total (EUR) |
|---|---|---|---|---|---|

## Moving to another machine

1. Install the tools in the *Tools* table at the listed versions (or newer, and record the new versions).
2. Re-download the models in the *Models* table and verify their SHA256.
3. Re-fetch the datasets in the *Datasets* table at the listed revisions.
4. Copy `.env.example` to `.env` and fill in your own API keys.
5. Add the new machine to the *Machines* table; results are always tagged with the machine they ran on.

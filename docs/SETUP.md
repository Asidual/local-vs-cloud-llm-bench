# Setup

How to reproduce the benchmark on another Windows machine with an NVIDIA GPU. Linux works for the client and the tests; the server commands differ (llama.cpp's Linux CUDA build, `ollama serve` with exported variables).

## 1. Tools

- Windows 11, an NVIDIA GPU with a driver that supports CUDA 13 (`nvidia-smi` shows "CUDA Version: 13.x" or higher). Development machine: RTX A3000 Laptop 12 GB, driver 596.72, i7-12700H, 32 GB RAM.
- [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv: `uv python install 3.12`.
- [Ollama](https://ollama.com) for the Ollama target (0.40.23 used).
- Git.

```powershell
uv sync
uv run pytest -q
```

## 2. Assets

```powershell
uv run llmbench fetch              # about 14 GB: llama.cpp CUDA build + runtime, two GGUF files
uv run llmbench fetch --check      # every line must say "ok"
Copy-Item targets.example.toml targets.toml
```

`fetch` downloads each file to `downloads/<file>.part`, checks size and sha256 against `models/manifest.toml`, then moves it into place; zip archives are unpacked into `bin/`. A file that fails the check is deleted.

## 3. Before a measurement

- Laptop on mains power; note the Windows power plan in the run's notes.
- Close programs that use the GPU (browsers with hardware acceleration, games, video calls).
- `git status` clean: a run records whether the code was committed, and published numbers must come from committed code.
- One server at a time: the benchmark measures one target while nothing else loads the GPU.

## 4. llama.cpp

One quantization at a time; the exact command of each target is its `server_cmd` in `targets.toml`.

```powershell
bin\llama-server.exe -m models\Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf --alias llama-3.1-8b-instruct-q4km -ngl 99 -c 65536 --parallel 32 --kv-unified -fa on -ctk q8_0 -ctv q8_0 --port 8080
```

In a second terminal:

```powershell
uv run llmbench check --target llamacpp-q4km
uv run llmbench run --target llamacpp-q4km
```

Context budget: llama-server splits `-c` across `--parallel` slots. The longest prompt is about 1,000 tokens plus 256 output, so each slot gets 2,048. The KV cache in `q8_0` (needs flash attention, `-fa on`) keeps 32 slots near 4.5 GiB next to the 4.6 GiB of Q4_K_M weights. Q8_0 weights leave room for 16 slots only (`-c 32768 --parallel 16`, run with `--concurrency 1,2,4,8,12,16`).

Keep `--kv-unified`: the slots then share one KV cache. With separate caches (what build b13548 does when `--parallel` is set and the flag is left out), decoding two users on a server whose 32 slots had all been used took about twice as long per token as on a fresh server (18.9 to 38.7 ms), as if their requests were not batched.

## 5. Ollama

The benchmark runs its own Ollama server on port 11435 with its own settings; the Ollama app on 11434 stays as it is (idle, it holds no model in memory).

```powershell
"FROM ./Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf" | Out-File -Encoding ascii models\Modelfile.q4km
$env:OLLAMA_HOST="127.0.0.1:11435"; $env:OLLAMA_NUM_PARALLEL=32; $env:OLLAMA_CONTEXT_LENGTH=2048; $env:OLLAMA_FLASH_ATTENTION=1; $env:OLLAMA_KV_CACHE_TYPE="q8_0"; ollama serve
```

In a second terminal:

```powershell
$env:OLLAMA_HOST="127.0.0.1:11435"; ollama create llama31-8b-q4km-bench -f models\Modelfile.q4km
uv run llmbench run --target ollama-q4km
```

The Modelfile sets no chat template: Ollama reads it from the GGUF metadata (`ollama show llama31-8b-q4km-bench` says `template source gguf_chat_template`). The model is copied into Ollama's own store (about 4.6 GiB); remove it with `ollama rm llama31-8b-q4km-bench`.

## 6. Results

```powershell
uv run llmbench report (Get-ChildItem results\raw\*.json | ForEach-Object FullName) --out table.md
```

`results/raw/` is git-ignored. Runs behind published numbers are copied to `results/<milestone>/runs/` and committed with the report.

## 7. Hosted APIs (M3)

A hosted target names the environment variable that holds its key (`api_key_env`); set it in the shell before the run. Keys never go into `targets.toml` or any file in the repository.

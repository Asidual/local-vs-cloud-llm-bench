# Assets

Everything the benchmark downloads. None of it is stored in this repository; `models/manifest.toml` holds the same list in machine-readable form, and `uv run llmbench fetch` downloads and checks it (`--check` verifies what is on disk).

| Name | What | Source (pinned) | Size | sha256 | Licence | Goes to |
|---|---|---|---|---|---|---|
| `llama-cpp-cuda-win` | llama.cpp b13548, Windows x64, CUDA 13.5 build (`llama-server.exe`) | [ggml-org/llama.cpp release b13548](https://github.com/ggml-org/llama.cpp/releases/tag/b13548), `llama-b13548-bin-win-cuda-13.5-x64.zip` | 229 MiB | `0bc52f49…5d5a5da2` | MIT | `bin/` (zip kept in `downloads/`) |
| `cudart-win` | CUDA 13.5 runtime DLLs for that build | same release, `cudart-llama-bin-win-cuda-13.5-x64.zip` | 407 MiB | `c2bf4cc2…844e9cba` | NVIDIA CUDA Toolkit EULA (redistributable) | `bin/` (zip kept in `downloads/`) |
| `llama-3.1-8b-instruct-q4_k_m` | Llama 3.1 8B Instruct, GGUF Q4_K_M | [bartowski/Meta-Llama-3.1-8B-Instruct-GGUF](https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF) at commit `bf5b95e` | 4.58 GiB | `7b064f58…3033557c` | Llama 3.1 Community License | `models/` |
| `llama-3.1-8b-instruct-q8_0` | Llama 3.1 8B Instruct, GGUF Q8_0 | same repository and commit | 7.95 GiB | `9da71c45…393b6283` | Llama 3.1 Community License | `models/` |

Full sha256 values are in `models/manifest.toml`. The model weights are Meta's; using them means accepting the Llama 3.1 Community License and its acceptable-use policy.

## Software installed, not downloaded through the manifest

| Tool | Version used | Why |
|---|---|---|
| NVIDIA driver | 596.72 | CUDA 13 runtime for llama.cpp; `nvidia-smi` for memory and power |
| Ollama | 0.40.23 | the second local runtime; its models live in Ollama's own store (`llama31-8b-q4km-bench`, created from the Q4_K_M file above) |
| uv | any recent | Python 3.12 and dependencies |

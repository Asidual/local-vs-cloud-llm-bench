| Target | Runtime | Quant | Conc. | TTFT p50 (ms) | TTFT p95 (ms) | TPOT p50 (ms) | TPOT p95 (ms) | Per-user tok/s | Total tok/s | Peak VRAM (MiB) | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|
| llamacpp-q4km | llama.cpp | Q4_K_M | 1 | 45 | 205 | 17.3 | 17.8 | 57.7 | 56.1 | 9,191 | 0/16 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 8 | 171 | 256 | 39.0 | 67.0 | 25.6 | 155.1 | 9,193 | 0/32 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 32 | 260 | 1,421 | 70.1 | 114.4 | 14.3 | 319.5 | 9,193 | 0/128 |
| llamacpp-q8 | llama.cpp | Q8_0 | 1 | 56 | 219 | 27.6 | 28.1 | 36.2 | 35.6 | 10,087 | 0/16 |
| llamacpp-q8 | llama.cpp | Q8_0 | 8 | 191 | 259 | 54.2 | 84.3 | 18.4 | 115.5 | 10,089 | 0/32 |
| llamacpp-q8 | llama.cpp | Q8_0 | 16 | 208 | 370 | 49.6 | 113.9 | 20.2 | 197.7 | 10,089 | 0/64 |
| ollama-q4km | ollama | Q4_K_M | 1 | 52 | 1,675 | 17.2 | 17.6 | 58.0 | 51.3 | 9,207 | 0/16 |
| ollama-q4km | ollama | Q4_K_M | 8 | 159 | 194 | 36.4 | 56.1 | 27.5 | 175.1 | 9,209 | 0/32 |
| ollama-q4km | ollama | Q4_K_M | 32 | 214 | 9,023 | 66.5 | 121.4 | 15.0 | 295.2 | 9,209 | 0/128 |

**Host**

- `{"cpu": "12th Gen Intel(R) Core(TM) i7-12700H", "gpus": [{"driver": "596.72", "memory_total_mib": "12288", "name": "NVIDIA RTX A3000 12GB Laptop GPU"}], "ram_gib": 31.7}`

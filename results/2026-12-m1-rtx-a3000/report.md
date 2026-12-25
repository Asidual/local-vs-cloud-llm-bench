# M1 Local capacity: RTX A3000 Laptop 12 GB

**Llama 3.1 8B Q4_K_M on llama.cpp serves 32 users at once within the chat SLO on a laptop GPU, the highest level tested. Ollama, on the same file and GPU, holds it up to 4.** llama.cpp needs `--kv-unified` for this: without it, its speed at partial load halves once every slot has been used.

Measured on 21 and 22 December 2026. SLO (draft, `slo.toml`): first token within 1 s for 95 % of requests, at least 10 tokens/s for the median user, no failed request, in every repeat.

## Capacity

| Setup | Users arriving over 5 s | All users at once (burst) | What stops it |
|---|---|---|---|
| llama.cpp Q4_K_M | **32** (highest level tested) | 24 | burst at 32: TTFT p95 1.16–1.21 s |
| llama.cpp Q8_0 | **16** (its slot limit in 12 GB) | 16 | nothing up to 16 |
| Ollama Q4_K_M | **4** | 2 | decode below 10 tokens/s per user |

Ollama's burst result of 2 comes from one repeat (`burst_r3`) in which the GPU clock fell as low as 210 MHz during the levels from 2 to 8 users; the other two repeats pass at 4. Every level and failing condition: [`capacity.md`](capacity.md).

## Speed

Median of 3 repeats, users arriving over 5 s:

| Setup | Users | TTFT p50 / p95 | Tokens/s per user | Tokens/s total | GPU energy per token |
|---|---|---|---|---|---|
| llama.cpp Q4_K_M | 1 | 48 / 96 ms | 56.7 | 55 | 1.93 J |
| llama.cpp Q4_K_M | 8 | 70 / 83 ms | 38.2 | 255 | 0.39 J |
| llama.cpp Q4_K_M | 16 | 88 / 122 ms | 28.4 | 384 | 0.25 J |
| llama.cpp Q4_K_M | 32 | 127 / 223 ms | 16.8 | 485 | 0.20 J |
| llama.cpp Q8_0 | 1 | 48 / 72 ms | 36.2 | 36 | 2.91 J |
| llama.cpp Q8_0 | 16 | 103 / 168 ms | 21.5 | 294 | 0.33 J |
| Ollama Q4_K_M | 1 | 73 / 96 ms | 52.9 | 52 | 1.80 J |
| Ollama Q4_K_M | 8 | 196 / 265 ms | 9.6 | 74 | 1.20 J |
| Ollama Q4_K_M | 32 | 195 / 329 ms | 13.7 | 299 | 0.29 J |

![Decode speed per user against users at once](charts/decode_per_user.svg)

![Time to first token, p95, against users at once](charts/ttft_p95.svg)

![Total output tokens per second against users at once](charts/total_throughput.svg)

Bands show the range of the three repeats. Every level, the burst rows, TTFT by prompt size and the throttling warnings: [`table.md`](table.md).

## Reading

- **Batching is what makes the laptop usable for a team.** From 1 to 32 users llama.cpp Q4_K_M produces 8.8 times more tokens per second, and each token costs about a tenth of the GPU energy. A million output tokens take about 0.06 kWh of GPU energy at 32 users and 0.54 kWh at one user.
- **Q8_0 is 36 % slower than Q4_K_M for one user** and leaves room for half the slots. Whether its answers are better is M2's question.
- **Ollama matches llama.cpp for one user (within 7 %) and falls behind from two.** Its first repeat batches well (137 tokens/s at 4 users), the next two do not (60 and 49).

## The slowdown at partial load

The first llama.cpp runs of this milestone were discarded. From the second repeat on, 2 users together got no more tokens per second than one, while 32 users were as fast as before. A test isolated the condition: 2 users on a fresh server, then 32 users to touch every slot, then 2 users again.

| TPOT p50 with 2 users | Trial | Fresh server | After 32 users |
|---|---|---|---|
| Separate KV caches (flag left out) | 1 | 18.9 ms | 38.7 ms |
| Separate KV caches (flag left out) | 2 | 27.8 ms | 71.8 ms |
| `--kv-unified` | 1 | 18.8 ms | 30.6 ms, GPU clock at 675 MHz |
| `--kv-unified` | 2 | 30.9 ms | 27.5 ms |

The trials ran at different GPU temperatures, so compare within a row. The test alone was not conclusive for `--kv-unified`, because of the first trial; the full runs are: with the flag, the three ramp repeats agree within 3 % on decode speed for 2 to 16 users.

Ollama shows the same pattern. It exposes no equivalent setting that we know of, and we did not test whether the cause is the same. The cause inside llama.cpp was not investigated either.

## Method

- Machine: Intel i7-12700H, 32 GB RAM, NVIDIA RTX A3000 Laptop GPU 12 GB, driver 596.72, Windows 11, mains power, Windows power plan "Balanced".
- Model: Llama 3.1 8B Instruct, GGUF Q4_K_M and Q8_0 (assets and sha256 in `docs/ASSETS.md`).
- Servers: llama.cpp b13548 (CUDA 13.5), flash attention, KV cache q8_0, `--kv-unified`, 32 slots on 65,536 tokens (Q8_0: 16 slots on 32,768); Ollama 0.40.23 on the same Q4_K_M file, 32 parallel requests, 2,048 tokens each, same KV settings. Exact commands in each run file (`target.server_cmd`).
- Load: closed loop, `max(16, 4 × users)` requests per level, fixed 16-prompt set (sha256 in every run file), temperature 0, at most 256 output tokens. 3 repeats of the sweep per setup and arrival mode, on one server.
- Code: commit `550a4ac` for llama.cpp, `9a0de98` for Ollama, no uncommitted changes; 0 failed requests in the published runs.

## Limits

- **The laptop throttles.** The GPU sits at 87–89 °C in almost every level, with a median clock mostly between 1,150 and 1,600 MHz against a peak of 1,815. In the slot test, after hours of runs, the same level was up to 2–3 times slower. A cooled desktop card would do better.
- **The runtimes did not start equally cool.** Each llama.cpp block started at 55 °C or less; Ollama's started at about 65 °C (ramp) and 56 °C (burst). Median clocks were up to about a quarter lower in Ollama’s ramp runs, too little to explain a throughput gap of up to 4 times.
- Ollama's three burst repeats were run again: the laptop had gone to sleep during the first attempt, causing 11 timeouts.
- 32 is the highest level tested, not a measured limit. Users here send the next message as soon as the answer ends; a real team pauses, so 32 users at once stands for more than 32 people.
- The 5 s ramp counts in a level's wall time, so total throughput at high concurrency is slightly understated.
- Energy is the GPU's alone, without CPU, screen and power supply losses.
- One prompt mix, up to about 1,000 prompt tokens.

## First single runs (superseded)

One run per setup on 20 December (commit `84a2158`), with all users starting at once and without `--kv-unified`. Kept in [`runs/superseded/`](runs/superseded/) because the arrival decision rests on them. Ollama's TTFT p95 of 9.0 s at 32 users came from there (M1 T5):

- **It is not prefill.** At 32 users the TTFT p95 is the same for short, medium and long prompts (Ollama 8.7 / 9.0 / 9.4 s; llama.cpp 1.42 / 1.42 / 1.43 s).
- **It is not a model reload.** Ollama's log shows one model load, before the run's warm-up.
- **It is the first wave.** The closed loop starts all users at the same instant. At 32 users exactly the first 32 of 128 requests are slow; every later request gets its first token within 1 s on both runtimes. With the first wave being 25 % of a level's requests, TTFT p95 measures that burst. Ollama handles the simultaneous start about six times slower than llama.cpp (8.3 s against 1.4 s median), then serves the steady state as well as llama.cpp.

This is why the main runs start a level's users over 5 seconds and the burst is reported apart. Neither Ollama's 8 s first wave at 32 users nor its single 5.4 s stall at one user came back in the repeats: its burst TTFT p95 at 32 users is now 1.1–1.4 s.

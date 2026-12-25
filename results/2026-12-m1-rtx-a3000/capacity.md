**SLO**: TTFT p95 ≤ 1000 ms, TPOT p50 ≤ 100 ms (≥ 10 tok/s per user), errors ≤ 0, in every repeat.

**ollama-q4km**: capacity 4 (ollama Q4_K_M, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 247 | 19.1 | 0/48 | pass |
| 2 | 3 | 173 | 41.7 | 0/48 | pass |
| 4 | 3 | 208 | 77.7 | 0/48 | pass |
| 8 | 3 | 283 | 129.4 | 0/96 | fail: TPOT p50 104 ms > 100; TPOT p50 129 ms > 100 |
| 12 | 3 | 399 | 162.8 | 0/144 | fail: TPOT p50 133 ms > 100; TPOT p50 163 ms > 100 |
| 16 | 3 | 449 | 161.5 | 0/192 | fail: TPOT p50 162 ms > 100; TPOT p50 160 ms > 100 |
| 24 | 3 | 448 | 174.4 | 0/288 | fail: TPOT p50 104 ms > 100; TPOT p50 174 ms > 100; TPOT p50 156 ms > 100 |
| 32 | 3 | 337 | 73.9 | 0/384 | pass (above a failing level, not counted) |

**ollama-q4km (burst)**: capacity 2 (ollama Q4_K_M, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 253 | 17.8 | 0/48 | pass |
| 2 | 3 | 185 | 51.8 | 0/48 | pass |
| 4 | 3 | 9,170 | 154.8 | 0/48 | fail: TTFT p95 9,170 ms > 1,000; TPOT p50 155 ms > 100 |
| 8 | 3 | 7,895 | 284.2 | 0/96 | fail: TPOT p50 130 ms > 100; TTFT p95 7,895 ms > 1,000; TPOT p50 284 ms > 100 |
| 12 | 3 | 582 | 159.9 | 0/144 | fail: TPOT p50 160 ms > 100; TPOT p50 157 ms > 100 |
| 16 | 3 | 729 | 166.8 | 0/192 | fail: TPOT p50 167 ms > 100; TPOT p50 164 ms > 100 |
| 24 | 3 | 992 | 162.8 | 0/288 | fail: TPOT p50 146 ms > 100; TPOT p50 163 ms > 100 |
| 32 | 3 | 1,383 | 63.6 | 0/384 | fail: TTFT p95 1,383 ms > 1,000; TTFT p95 1,137 ms > 1,000; TTFT p95 1,230 ms > 1,000 |

**llamacpp-q4km**: capacity 32 (llama.cpp Q4_K_M, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 217 | 18.0 | 0/48 | pass |
| 2 | 3 | 100 | 19.7 | 0/48 | pass |
| 4 | 3 | 120 | 22.4 | 0/48 | pass |
| 8 | 3 | 110 | 26.3 | 0/96 | pass |
| 12 | 3 | 118 | 31.4 | 0/144 | pass |
| 16 | 3 | 179 | 35.5 | 0/192 | pass |
| 24 | 3 | 163 | 45.8 | 0/288 | pass |
| 32 | 3 | 238 | 61.5 | 0/384 | pass |

**llamacpp-q4km (burst)**: capacity 24 (llama.cpp Q4_K_M, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 63 | 17.7 | 0/48 | pass |
| 2 | 3 | 80 | 19.3 | 0/48 | pass |
| 4 | 3 | 100 | 22.0 | 0/48 | pass |
| 8 | 3 | 203 | 26.3 | 0/96 | pass |
| 12 | 3 | 348 | 31.0 | 0/144 | pass |
| 16 | 3 | 478 | 35.5 | 0/192 | pass |
| 24 | 3 | 785 | 45.3 | 0/288 | pass |
| 32 | 3 | 1,213 | 58.8 | 0/384 | fail: TTFT p95 1,213 ms > 1,000; TTFT p95 1,157 ms > 1,000; TTFT p95 1,190 ms > 1,000 |

**llamacpp-q8**: capacity 16 (llama.cpp Q8_0, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 187 | 27.6 | 0/48 | pass |
| 2 | 3 | 95 | 29.0 | 0/48 | pass |
| 4 | 3 | 109 | 32.5 | 0/48 | pass |
| 8 | 3 | 128 | 36.9 | 0/96 | pass |
| 12 | 3 | 138 | 43.0 | 0/144 | pass |
| 16 | 3 | 217 | 48.1 | 0/192 | pass |

**llamacpp-q8 (burst)**: capacity 16 (llama.cpp Q8_0, 3 run(s))

| Conc. | Runs | Worst TTFT p95 (ms) | Worst TPOT p50 (ms) | Errors | Verdict |
|---|---|---|---|---|---|
| 1 | 3 | 72 | 27.6 | 0/48 | pass |
| 2 | 3 | 98 | 29.1 | 0/48 | pass |
| 4 | 3 | 100 | 31.9 | 0/48 | pass |
| 8 | 3 | 200 | 36.5 | 0/96 | pass |
| 12 | 3 | 324 | 42.1 | 0/144 | pass |
| 16 | 3 | 524 | 47.0 | 0/192 | pass |

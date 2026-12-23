| Target | Runtime | Quant | Conc. | Runs | TTFT p50 (ms) | TTFT p95 (ms) | TPOT p50 (ms) | TPOT p95 (ms) | Per-user tok/s | Total tok/s | Peak VRAM (MiB) | J/token | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama-q4km | ollama | Q4_K_M | 1 | 3 | 73 (70–99) | 96 (95–247) | 18.9 (18.0–19.1) | 19.3 (18.6–19.4) | 52.9 (52.4–55.7) | 51.8 (51.3–53.2) | 9,209 (9,205–9,209) | 1.80 (1.79–1.96) | 0/48 |
| ollama-q4km | ollama | Q4_K_M | 2 | 3 | 96 (96–105) | 135 (100–173) | 39.0 (20.9–41.7) | 42.2 (38.8–43.2) | 25.6 (24.0–47.9) | 51.7 (47.6–79.0) | 9,209 (9,205–9,209) | 1.71 (1.18–1.88) | 0/48 |
| ollama-q4km | ollama | Q4_K_M | 4 | 3 | 138 (113–146) | 191 (187–208) | 59.9 (24.3–77.7) | 80.2 (26.8–83.5) | 16.7 (12.9–41.2) | 59.8 (49.4–137.2) | 9,209 | 1.48 (0.66–1.81) | 0/48 |
| ollama-q4km | ollama | Q4_K_M | 8 | 3 | 196 (140–249) | 265 (262–283) | 104.0 (43.0–129.4) | 125.0 (71.6–148.9) | 9.6 (7.7–23.2) | 74.0 (57.9–139.5) | 9,209 | 1.20 (0.64–1.53) | 0/96 |
| ollama-q4km | ollama | Q4_K_M | 12 | 3 | 275 (159–324) | 343 (200–399) | 133.0 (74.4–162.8) | 156.5 (86.3–177.6) | 7.5 (6.1–13.4) | 84.7 (71.2–154.1) | 9,209 | 1.05 (0.57–1.25) | 0/144 |
| ollama-q4km | ollama | Q4_K_M | 16 | 3 | 318 (176–325) | 408 (245–449) | 159.5 (76.5–161.5) | 180.7 (95.5–193.7) | 6.3 (6.2–13.1) | 89.0 (87.3–177.6) | 9,209 | 1.00 (0.49–1.01) | 0/192 |
| ollama-q4km | ollama | Q4_K_M | 24 | 3 | 321 (232–358) | 430 (356–448) | 156.4 (103.5–174.4) | 183.4 (128.6–194.2) | 6.4 (5.7–9.7) | 130.0 (125.4–201.0) | 9,209 | 0.67 (0.44–0.71) | 0/288 |
| ollama-q4km | ollama | Q4_K_M | 32 | 3 | 195 (193–195) | 329 (289–337) | 72.9 (72.4–73.9) | 128.6 (122.4–136.0) | 13.7 (13.5–13.8) | 298.7 (294.1–303.8) | 9,209 | 0.29 (0.28–0.29) | 0/384 |
| ollama-q4km (burst) | ollama | Q4_K_M | 1 | 3 | 86 (79–95) | 131 (110–253) | 17.7 (17.3–17.8) | 18.1 (17.7–18.2) | 56.5 (56.2–57.7) | 54.7 (54.6–55.4) | 9,209 (9,205–9,209) | 1.89 (1.87–2.00) | 0/48 |
| ollama-q4km (burst) | ollama | Q4_K_M | 2 | 3 | 109 (92–119) | 172 (109–185) | 39.5 (18.8–51.8) | 40.1 (39.7–174.0) | 25.3 (19.3–53.1) | 49.9 (26.9–83.3) | 9,209 (9,205–9,209) | 1.96 (1.31–2.59) | 0/48 |
| ollama-q4km (burst) | ollama | Q4_K_M | 4 | 3 | 155 (139–5,119) | 206 (195–9,170) | 74.8 (22.8–154.8) | 79.2 (27.8–203.5) | 13.4 (6.5–43.8) | 52.4 (22.2–150.4) | 9,209 | 1.84 (0.65–2.77) | 0/48 |
| ollama-q4km (burst) | ollama | Q4_K_M | 8 | 3 | 253 (170–4,141) | 403 (344–7,895) | 130.2 (41.3–284.2) | 139.6 (59.6–371.2) | 7.7 (3.5–24.2) | 60.3 (28.6–157.6) | 9,209 | 1.63 (0.62–1.89) | 0/96 |
| ollama-q4km (burst) | ollama | Q4_K_M | 12 | 3 | 310 (185–333) | 536 (379–582) | 156.8 (43.6–159.9) | 181.7 (81.1–196.3) | 6.4 (6.2–22.9) | 77.9 (71.0–197.8) | 9,209 | 1.14 (0.51–1.39) | 0/144 |
| ollama-q4km (burst) | ollama | Q4_K_M | 16 | 3 | 366 (245–400) | 688 (662–729) | 163.6 (64.4–166.8) | 190.1 (91.0–205.2) | 6.1 (6.0–15.5) | 88.7 (86.1–206.6) | 9,209 | 1.08 (0.49–1.11) | 0/192 |
| ollama-q4km (burst) | ollama | Q4_K_M | 24 | 3 | 347 (243–377) | 990 (846–992) | 146.2 (84.5–162.8) | 164.7 (102.9–181.0) | 6.8 (6.1–11.8) | 146.3 (131.7–253.2) | 9,209 | 0.68 (0.40–0.74) | 0/288 |
| ollama-q4km (burst) | ollama | Q4_K_M | 32 | 3 | 251 (229–253) | 1,230 (1,137–1,383) | 63.3 (62.3–63.6) | 125.7 (121.2–128.2) | 15.8 (15.7–16.1) | 327.5 (325.1–329.3) | 9,209 | 0.30 (0.29–0.31) | 0/384 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 1 | 3 | 48 (41–56) | 96 (71–217) | 17.6 (17.5–18.0) | 18.3 (17.9–19.2) | 56.7 (55.5–57.0) | 55.3 (54.1–55.5) | 9,265 (9,263–9,265) | 1.93 (1.82–2.02) | 0/48 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 2 | 3 | 57 (55–62) | 75 (72–100) | 19.3 (19.1–19.7) | 19.9 (19.7–20.1) | 51.8 (50.9–52.4) | 97.5 (96.2–97.7) | 9,265 (9,263–9,265) | 1.05 (1.05–1.12) | 0/48 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 4 | 3 | 61 (59–70) | 79 (75–120) | 21.9 (21.9–22.4) | 22.9 (22.4–23.2) | 45.7 (44.7–45.7) | 154.5 (154.2–154.5) | 9,265 | 0.66 (0.64–0.71) | 0/48 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 8 | 3 | 70 (69–74) | 83 (82–110) | 26.2 (26.1–26.3) | 26.8 (26.6–27.4) | 38.2 (38.0–38.3) | 254.7 (253.7–257.0) | 9,265 (9,265–9,267) | 0.39 (0.38–0.43) | 0/96 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 12 | 3 | 76 (75–79) | 103 (99–118) | 31.1 (31.1–31.4) | 32.0 (31.9–32.6) | 32.1 (31.9–32.2) | 328.8 (325.5–329.9) | 9,267 (9,265–9,267) | 0.31 (0.29–0.32) | 0/144 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 16 | 3 | 88 (83–89) | 122 (122–179) | 35.2 (34.5–35.5) | 36.1 (35.7–36.9) | 28.4 (28.1–29.0) | 383.5 (378.0–388.8) | 9,267 | 0.25 (0.25–0.27) | 0/192 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 24 | 3 | 101 (97–104) | 160 (140–163) | 45.7 (44.0–45.8) | 47.2 (45.3–47.3) | 21.9 (21.8–22.7) | 457.8 (457.1–475.7) | 9,267 (9,265–9,267) | 0.21 (0.21–0.21) | 0/288 |
| llamacpp-q4km | llama.cpp | Q4_K_M | 32 | 3 | 127 (118–130) | 223 (217–238) | 59.4 (56.3–61.5) | 61.6 (59.0–63.3) | 16.8 (16.3–17.8) | 485.0 (466.6–504.9) | 9,267 | 0.20 (0.19–0.20) | 0/384 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 1 | 3 | 39 (36–40) | 59 (59–63) | 17.6 (17.1–17.7) | 18.2 (17.4–18.4) | 56.8 (56.6–58.3) | 55.9 (55.8–57.5) | 9,265 (9,265–9,267) | 1.87 (1.87–2.05) | 0/48 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 2 | 3 | 55 (53–55) | 75 (67–80) | 19.3 (18.7–19.3) | 19.9 (19.2–20.0) | 51.8 (51.8–53.6) | 101.7 (100.7–104.2) | 9,267 (9,265–9,267) | 1.02 (1.01–1.07) | 0/48 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 4 | 3 | 63 (62–63) | 92 (84–100) | 21.9 (21.7–22.0) | 22.4 (22.1–22.4) | 45.7 (45.4–46.0) | 168.8 (165.0–169.2) | 9,265 | 0.61 (0.59–0.63) | 0/48 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 8 | 3 | 81 (78–82) | 177 (167–203) | 25.9 (25.9–26.3) | 26.5 (26.5–26.6) | 38.5 (38.1–38.7) | 275.6 (275.1–276.3) | 9,265 | 0.37 (0.36–0.38) | 0/96 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 12 | 3 | 86 (85–87) | 309 (287–348) | 30.7 (30.4–31.0) | 31.5 (31.4–31.9) | 32.5 (32.2–32.9) | 353.8 (351.1–358.4) | 9,267 (9,265–9,267) | 0.28 (0.27–0.28) | 0/144 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 16 | 3 | 104 (104–106) | 465 (461–478) | 35.0 (34.4–35.5) | 37.0 (35.2–37.1) | 28.6 (28.2–29.0) | 404.1 (398.9–415.4) | 9,265 | 0.24 (0.24–0.24) | 0/192 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 24 | 3 | 114 (111–128) | 760 (753–785) | 44.5 (44.0–45.3) | 46.4 (45.4–47.4) | 22.5 (22.1–22.8) | 484.4 (473.5–491.8) | 9,265 (9,265–9,267) | 0.20 (0.20–0.20) | 0/288 |
| llamacpp-q4km (burst) | llama.cpp | Q4_K_M | 32 | 3 | 154 (151–161) | 1,190 (1,157–1,213) | 58.1 (57.9–58.8) | 60.6 (60.1–61.3) | 17.2 (17.0–17.3) | 501.4 (495.8–504.6) | 9,267 | 0.19 (0.19–0.19) | 0/384 |
| llamacpp-q8 | llama.cpp | Q8_0 | 1 | 3 | 48 (46–56) | 72 (65–187) | 27.6 (27.4–27.6) | 28.0 (27.8–28.0) | 36.2 (36.2–36.5) | 35.8 (35.8–35.9) | 10,125 (10,121–10,125) | 2.91 (2.89–3.26) | 0/48 |
| llamacpp-q8 | llama.cpp | Q8_0 | 2 | 3 | 76 (75–80) | 94 (93–95) | 28.9 (28.9–29.0) | 29.5 (29.4–29.6) | 34.6 (34.5–34.6) | 65.7 (65.1–65.8) | 10,125 (10,121–10,125) | 1.60 (1.55–1.68) | 0/48 |
| llamacpp-q8 | llama.cpp | Q8_0 | 4 | 3 | 80 (79–84) | 100 (94–109) | 32.3 (31.9–32.5) | 33.3 (32.9–33.4) | 31.0 (30.8–31.3) | 109.8 (108.1–110.1) | 10,125 (10,121–10,127) | 0.93 (0.92–0.98) | 0/48 |
| llamacpp-q8 | llama.cpp | Q8_0 | 8 | 3 | 88 (84–89) | 110 (105–128) | 36.8 (36.4–36.9) | 37.4 (37.0–37.6) | 27.2 (27.1–27.4) | 185.0 (184.8–186.0) | 10,125 (10,123–10,125) | 0.55 (0.53–0.55) | 0/96 |
| llamacpp-q8 | llama.cpp | Q8_0 | 12 | 3 | 94 (90–96) | 118 (113–138) | 42.1 (41.6–43.0) | 42.9 (42.3–44.3) | 23.7 (23.2–24.1) | 247.7 (241.5–251.1) | 10,125 (10,125–10,127) | 0.40 (0.39–0.40) | 0/144 |
| llamacpp-q8 | llama.cpp | Q8_0 | 16 | 3 | 103 (102–104) | 168 (136–217) | 46.5 (45.9–48.1) | 48.1 (46.7–50.6) | 21.5 (20.8–21.8) | 294.3 (284.6–297.2) | 10,127 (10,125–10,127) | 0.33 (0.33–0.34) | 0/192 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 1 | 3 | 47 (46–51) | 70 (70–72) | 27.6 (27.6–27.6) | 28.1 (28.0–28.1) | 36.2 (36.2–36.2) | 35.9 (35.8–35.9) | 10,125 | 2.91 (2.89–3.16) | 0/48 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 2 | 3 | 73 (71–76) | 98 (92–98) | 28.9 (28.9–29.1) | 29.6 (29.5–29.7) | 34.6 (34.4–34.6) | 67.4 (67.3–67.8) | 10,127 | 1.54 (1.51–1.56) | 0/48 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 4 | 3 | 84 (82–86) | 98 (96–100) | 31.9 (31.7–31.9) | 32.4 (32.4–32.4) | 31.4 (31.3–31.5) | 117.4 (117.2–119.7) | 10,125 | 0.87 (0.86–0.88) | 0/48 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 8 | 3 | 95 (92–104) | 188 (186–200) | 36.5 (36.5–36.5) | 37.0 (36.9–37.0) | 27.4 (27.4–27.4) | 196.4 (195.2–198.7) | 10,127 | 0.52 (0.50–0.52) | 0/96 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 12 | 3 | 108 (108–111) | 312 (293–324) | 41.9 (41.8–42.1) | 42.6 (42.4–43.5) | 23.9 (23.7–23.9) | 258.8 (257.2–260.3) | 10,125 (10,125–10,127) | 0.38 (0.38–0.38) | 0/144 |
| llamacpp-q8 (burst) | llama.cpp | Q8_0 | 16 | 3 | 128 (122–132) | 508 (496–524) | 45.8 (45.6–47.0) | 47.2 (46.7–48.4) | 21.8 (21.3–21.9) | 310.1 (302.5–310.1) | 10,127 | 0.32 (0.32–0.32) | 0/192 |

Repeated setups: median of the runs, (min–max) when they differ.

**Warnings**

- 20261221T161646Z_ollama-q4km_r1 c=1: median SM clock 1335 MHz is 26% below its maximum 1800 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=2: median SM clock 1125 MHz is 20% below its maximum 1410 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=4: median SM clock 1305 MHz is 28% below its maximum 1815 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=8: median SM clock 1290 MHz is 25% below its maximum 1710 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=12: median SM clock 1215 MHz is 32% below its maximum 1800 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=16: median SM clock 1260 MHz is 15% below its maximum 1485 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=24: median SM clock 1260 MHz is 31% below its maximum 1815 MHz, likely throttling.
- 20261221T161646Z_ollama-q4km_r1 c=32: median SM clock 1260 MHz is 30% below its maximum 1800 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=1: median SM clock 1140 MHz is 33% below its maximum 1695 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=2: median SM clock 1170 MHz is 33% below its maximum 1755 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=4: median SM clock 1170 MHz is 35% below its maximum 1800 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=8: median SM clock 1170 MHz is 24% below its maximum 1530 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=12: median SM clock 1170 MHz is 35% below its maximum 1800 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=16: median SM clock 1170 MHz is 20% below its maximum 1470 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=24: median SM clock 1215 MHz is 26% below its maximum 1650 MHz, likely throttling.
- 20261221T162442Z_ollama-q4km_r2 c=32: median SM clock 1245 MHz is 27% below its maximum 1710 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=1: median SM clock 1125 MHz is 32% below its maximum 1665 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=8: median SM clock 1155 MHz is 17% below its maximum 1395 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=12: median SM clock 1140 MHz is 22% below its maximum 1455 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=16: median SM clock 1170 MHz is 20% below its maximum 1455 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=24: median SM clock 1185 MHz is 23% below its maximum 1530 MHz, likely throttling.
- 20261221T163646Z_ollama-q4km_r3 c=32: median SM clock 1215 MHz is 32% below its maximum 1785 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=1: median SM clock 1425 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=8: median SM clock 1395 MHz is 22% below its maximum 1800 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=12: median SM clock 1425 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=16: median SM clock 1425 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=24: median SM clock 1410 MHz is 22% below its maximum 1815 MHz, likely throttling.
- 20261222T160621Z_ollama-q4km_burst_r1 c=32: median SM clock 1395 MHz is 23% below its maximum 1815 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=2: median SM clock 1305 MHz is 28% below its maximum 1815 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=4: median SM clock 1275 MHz is 30% below its maximum 1815 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=8: median SM clock 1290 MHz is 17% below its maximum 1545 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=12: median SM clock 1290 MHz is 29% below its maximum 1815 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=16: median SM clock 1320 MHz is 27% below its maximum 1815 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=24: median SM clock 1350 MHz is 25% below its maximum 1800 MHz, likely throttling.
- 20261222T161318Z_ollama-q4km_burst_r2 c=32: median SM clock 1365 MHz is 25% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=1: median SM clock 1305 MHz is 22% below its maximum 1680 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=2: median SM clock 690 MHz is 62% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=4: median SM clock 1170 MHz is 36% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=8: median SM clock 1110 MHz is 33% below its maximum 1650 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=12: median SM clock 1170 MHz is 36% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=16: median SM clock 1260 MHz is 31% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=24: median SM clock 1350 MHz is 26% below its maximum 1815 MHz, likely throttling.
- 20261222T162549Z_ollama-q4km_burst_r3 c=32: median SM clock 1350 MHz is 26% below its maximum 1815 MHz, likely throttling.
- 20261222T191822Z_llamacpp-q4km_r1 c=1: median SM clock 1440 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T191822Z_llamacpp-q4km_r1 c=2: median SM clock 1350 MHz is 15% below its maximum 1590 MHz, likely throttling.
- 20261222T191822Z_llamacpp-q4km_r1 c=32: median SM clock 1500 MHz is 16% below its maximum 1785 MHz, likely throttling.
- 20261222T192303Z_llamacpp-q4km_r2 c=1: median SM clock 1320 MHz is 23% below its maximum 1725 MHz, likely throttling.
- 20261222T192303Z_llamacpp-q4km_r2 c=2: median SM clock 1260 MHz is 29% below its maximum 1785 MHz, likely throttling.
- 20261222T192303Z_llamacpp-q4km_r2 c=24: median SM clock 1410 MHz is 22% below its maximum 1815 MHz, likely throttling.
- 20261222T192303Z_llamacpp-q4km_r2 c=32: median SM clock 1455 MHz is 20% below its maximum 1815 MHz, likely throttling.
- 20261222T192747Z_llamacpp-q4km_r3 c=24: median SM clock 1425 MHz is 17% below its maximum 1725 MHz, likely throttling.
- 20261222T192747Z_llamacpp-q4km_r3 c=32: median SM clock 1440 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T193318Z_llamacpp-q4km_burst_r1 c=16: median SM clock 1485 MHz is 18% below its maximum 1815 MHz, likely throttling.
- 20261222T193318Z_llamacpp-q4km_burst_r1 c=24: median SM clock 1440 MHz is 20% below its maximum 1800 MHz, likely throttling.
- 20261222T193318Z_llamacpp-q4km_burst_r1 c=32: median SM clock 1455 MHz is 19% below its maximum 1800 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=2: median SM clock 1245 MHz is 27% below its maximum 1710 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=8: median SM clock 1485 MHz is 17% below its maximum 1785 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=12: median SM clock 1455 MHz is 20% below its maximum 1815 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=16: median SM clock 1455 MHz is 20% below its maximum 1815 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=24: median SM clock 1380 MHz is 23% below its maximum 1800 MHz, likely throttling.
- 20261222T193744Z_llamacpp-q4km_burst_r2 c=32: median SM clock 1440 MHz is 19% below its maximum 1785 MHz, likely throttling.
- 20261222T194215Z_llamacpp-q4km_burst_r3 c=2: median SM clock 1230 MHz is 21% below its maximum 1560 MHz, likely throttling.
- 20261222T194215Z_llamacpp-q4km_burst_r3 c=12: median SM clock 1440 MHz is 17% below its maximum 1725 MHz, likely throttling.
- 20261222T194215Z_llamacpp-q4km_burst_r3 c=24: median SM clock 1395 MHz is 22% below its maximum 1800 MHz, likely throttling.
- 20261222T194215Z_llamacpp-q4km_burst_r3 c=32: median SM clock 1440 MHz is 20% below its maximum 1800 MHz, likely throttling.
- 20261222T194736Z_llamacpp-q8_r1 c=4: median SM clock 1320 MHz is 23% below its maximum 1725 MHz, likely throttling.
- 20261222T194736Z_llamacpp-q8_r1 c=12: median SM clock 1455 MHz is 16% below its maximum 1725 MHz, likely throttling.
- 20261222T194736Z_llamacpp-q8_r1 c=16: median SM clock 1425 MHz is 21% below its maximum 1815 MHz, likely throttling.
- 20261222T195213Z_llamacpp-q8_r2 c=4: median SM clock 1230 MHz is 25% below its maximum 1650 MHz, likely throttling.
- 20261222T195213Z_llamacpp-q8_r2 c=16: median SM clock 1470 MHz is 16% below its maximum 1755 MHz, likely throttling.
- 20261222T195650Z_llamacpp-q8_r3 c=1: median SM clock 1455 MHz is 16% below its maximum 1725 MHz, likely throttling.
- 20261222T195650Z_llamacpp-q8_r3 c=16: median SM clock 1485 MHz is 18% below its maximum 1800 MHz, likely throttling.
- 20261222T200211Z_llamacpp-q8_burst_r1 c=12: median SM clock 1470 MHz is 19% below its maximum 1815 MHz, likely throttling.
- 20261222T200638Z_llamacpp-q8_burst_r2 c=2: median SM clock 1395 MHz is 22% below its maximum 1785 MHz, likely throttling.
- 20261222T201105Z_llamacpp-q8_burst_r3 c=2: median SM clock 1425 MHz is 17% below its maximum 1710 MHz, likely throttling.
- 20261222T201105Z_llamacpp-q8_burst_r3 c=4: median SM clock 1252 MHz is 17% below its maximum 1515 MHz, likely throttling.
- 20261222T201105Z_llamacpp-q8_burst_r3 c=12: median SM clock 1470 MHz is 18% below its maximum 1800 MHz, likely throttling.
- 20261222T201105Z_llamacpp-q8_burst_r3 c=16: median SM clock 1455 MHz is 19% below its maximum 1800 MHz, likely throttling.

**Host**

- `{"cpu": "12th Gen Intel(R) Core(TM) i7-12700H", "gpus": [{"driver": "596.72", "memory_total_mib": "12288", "name": "NVIDIA RTX A3000 12GB Laptop GPU"}], "ram_gib": 31.7}`

**TTFT by prompt size** (successful requests, repeats pooled)

| Target | Conc. | Prompt size | Prompt tokens (mean) | Requests | TTFT p50 (ms) | TTFT p95 (ms) | TTFT max (ms) |
|---|---|---|---|---|---|---|---|
| ollama-q4km | 1 | short | 54 | 30 | 75 | 129 | 139 |
| ollama-q4km | 1 | medium | 245 | 12 | 77 | 170 | 173 |
| ollama-q4km | 1 | long | 824 | 6 | 81 | 374 | 469 |
| ollama-q4km | 2 | short | 54 | 30 | 98 | 150 | 188 |
| ollama-q4km | 2 | medium | 245 | 12 | 96 | 132 | 155 |
| ollama-q4km | 2 | long | 824 | 6 | 102 | 122 | 124 |
| ollama-q4km | 4 | short | 54 | 30 | 144 | 219 | 252 |
| ollama-q4km | 4 | medium | 245 | 12 | 141 | 175 | 179 |
| ollama-q4km | 4 | long | 824 | 6 | 141 | 164 | 166 |
| ollama-q4km | 8 | short | 54 | 60 | 203 | 273 | 301 |
| ollama-q4km | 8 | medium | 245 | 24 | 176 | 272 | 281 |
| ollama-q4km | 8 | long | 824 | 12 | 169 | 295 | 318 |
| ollama-q4km | 12 | short | 54 | 90 | 242 | 378 | 395 |
| ollama-q4km | 12 | medium | 245 | 36 | 209 | 361 | 403 |
| ollama-q4km | 12 | long | 824 | 18 | 192 | 403 | 430 |
| ollama-q4km | 16 | short | 54 | 120 | 280 | 424 | 468 |
| ollama-q4km | 16 | medium | 245 | 48 | 277 | 406 | 482 |
| ollama-q4km | 16 | long | 824 | 24 | 237 | 383 | 392 |
| ollama-q4km | 24 | short | 54 | 180 | 301 | 432 | 521 |
| ollama-q4km | 24 | medium | 245 | 72 | 304 | 430 | 456 |
| ollama-q4km | 24 | long | 824 | 36 | 273 | 433 | 462 |
| ollama-q4km | 32 | short | 54 | 240 | 199 | 322 | 434 |
| ollama-q4km | 32 | medium | 245 | 96 | 185 | 294 | 378 |
| ollama-q4km | 32 | long | 824 | 48 | 194 | 263 | 292 |
| ollama-q4km (burst) | 1 | short | 54 | 30 | 82 | 108 | 116 |
| ollama-q4km (burst) | 1 | medium | 245 | 12 | 107 | 165 | 170 |
| ollama-q4km (burst) | 1 | long | 824 | 6 | 97 | 406 | 503 |
| ollama-q4km (burst) | 2 | short | 54 | 30 | 107 | 173 | 177 |
| ollama-q4km (burst) | 2 | medium | 245 | 12 | 100 | 140 | 150 |
| ollama-q4km (burst) | 2 | long | 824 | 6 | 112 | 198 | 211 |
| ollama-q4km (burst) | 4 | short | 54 | 30 | 171 | 5,954 | 18,782 |
| ollama-q4km (burst) | 4 | medium | 245 | 12 | 181 | 5,779 | 5,918 |
| ollama-q4km (burst) | 4 | long | 824 | 6 | 193 | 4,750 | 5,690 |
| ollama-q4km (burst) | 8 | short | 54 | 60 | 258 | 7,498 | 8,176 |
| ollama-q4km (burst) | 8 | medium | 245 | 24 | 338 | 5,696 | 8,063 |
| ollama-q4km (burst) | 8 | long | 824 | 12 | 358 | 4,227 | 4,247 |
| ollama-q4km (burst) | 12 | short | 54 | 90 | 311 | 524 | 602 |
| ollama-q4km (burst) | 12 | medium | 245 | 36 | 303 | 554 | 591 |
| ollama-q4km (burst) | 12 | long | 824 | 18 | 301 | 559 | 586 |
| ollama-q4km (burst) | 16 | short | 54 | 120 | 353 | 688 | 760 |
| ollama-q4km (burst) | 16 | medium | 245 | 48 | 343 | 700 | 753 |
| ollama-q4km (burst) | 16 | long | 824 | 24 | 317 | 717 | 748 |
| ollama-q4km (burst) | 24 | short | 54 | 180 | 337 | 934 | 1,045 |
| ollama-q4km (burst) | 24 | medium | 245 | 72 | 354 | 989 | 1,030 |
| ollama-q4km (burst) | 24 | long | 824 | 36 | 377 | 999 | 1,025 |
| ollama-q4km (burst) | 32 | short | 54 | 240 | 251 | 1,271 | 1,454 |
| ollama-q4km (burst) | 32 | medium | 245 | 96 | 230 | 1,268 | 1,451 |
| ollama-q4km (burst) | 32 | long | 824 | 48 | 227 | 1,282 | 1,441 |
| llamacpp-q4km | 1 | short | 54 | 30 | 48 | 74 | 83 |
| llamacpp-q4km | 1 | medium | 245 | 12 | 48 | 144 | 146 |
| llamacpp-q4km | 1 | long | 824 | 6 | 69 | 357 | 431 |
| llamacpp-q4km | 2 | short | 54 | 30 | 55 | 84 | 105 |
| llamacpp-q4km | 2 | medium | 245 | 12 | 62 | 89 | 99 |
| llamacpp-q4km | 2 | long | 824 | 6 | 68 | 84 | 87 |
| llamacpp-q4km | 4 | short | 54 | 30 | 65 | 83 | 116 |
| llamacpp-q4km | 4 | medium | 245 | 12 | 61 | 104 | 129 |
| llamacpp-q4km | 4 | long | 824 | 6 | 64 | 84 | 86 |
| llamacpp-q4km | 8 | short | 54 | 60 | 73 | 101 | 110 |
| llamacpp-q4km | 8 | medium | 245 | 24 | 66 | 98 | 112 |
| llamacpp-q4km | 8 | long | 824 | 12 | 77 | 102 | 104 |
| llamacpp-q4km | 12 | short | 54 | 90 | 78 | 115 | 132 |
| llamacpp-q4km | 12 | medium | 245 | 36 | 74 | 89 | 107 |
| llamacpp-q4km | 12 | long | 824 | 18 | 76 | 89 | 96 |
| llamacpp-q4km | 16 | short | 54 | 120 | 89 | 129 | 210 |
| llamacpp-q4km | 16 | medium | 245 | 48 | 79 | 209 | 222 |
| llamacpp-q4km | 16 | long | 824 | 24 | 86 | 129 | 144 |
| llamacpp-q4km | 24 | short | 54 | 180 | 104 | 148 | 230 |
| llamacpp-q4km | 24 | medium | 245 | 72 | 99 | 209 | 245 |
| llamacpp-q4km | 24 | long | 824 | 36 | 96 | 144 | 233 |
| llamacpp-q4km | 32 | short | 54 | 240 | 124 | 182 | 387 |
| llamacpp-q4km | 32 | medium | 245 | 96 | 124 | 270 | 340 |
| llamacpp-q4km | 32 | long | 824 | 48 | 130 | 213 | 304 |
| llamacpp-q4km (burst) | 1 | short | 54 | 30 | 38 | 61 | 72 |
| llamacpp-q4km (burst) | 1 | medium | 245 | 12 | 35 | 42 | 44 |
| llamacpp-q4km (burst) | 1 | long | 824 | 6 | 49 | 57 | 58 |
| llamacpp-q4km (burst) | 2 | short | 54 | 30 | 53 | 72 | 78 |
| llamacpp-q4km (burst) | 2 | medium | 245 | 12 | 55 | 81 | 85 |
| llamacpp-q4km (burst) | 2 | long | 824 | 6 | 62 | 71 | 74 |
| llamacpp-q4km (burst) | 4 | short | 54 | 30 | 63 | 93 | 102 |
| llamacpp-q4km (burst) | 4 | medium | 245 | 12 | 63 | 95 | 100 |
| llamacpp-q4km (burst) | 4 | long | 824 | 6 | 68 | 95 | 97 |
| llamacpp-q4km (burst) | 8 | short | 54 | 60 | 76 | 181 | 208 |
| llamacpp-q4km (burst) | 8 | medium | 245 | 24 | 93 | 196 | 206 |
| llamacpp-q4km (burst) | 8 | long | 824 | 12 | 125 | 198 | 200 |
| llamacpp-q4km (burst) | 12 | short | 54 | 90 | 81 | 329 | 351 |
| llamacpp-q4km (burst) | 12 | medium | 245 | 36 | 99 | 340 | 352 |
| llamacpp-q4km (burst) | 12 | long | 824 | 18 | 90 | 342 | 347 |
| llamacpp-q4km (burst) | 16 | short | 54 | 120 | 102 | 467 | 482 |
| llamacpp-q4km (burst) | 16 | medium | 245 | 48 | 104 | 472 | 487 |
| llamacpp-q4km (burst) | 16 | long | 824 | 24 | 106 | 472 | 478 |
| llamacpp-q4km (burst) | 24 | short | 54 | 180 | 116 | 762 | 786 |
| llamacpp-q4km (burst) | 24 | medium | 245 | 72 | 109 | 772 | 788 |
| llamacpp-q4km (burst) | 24 | long | 824 | 36 | 133 | 778 | 786 |
| llamacpp-q4km (burst) | 32 | short | 54 | 240 | 156 | 1,191 | 1,226 |
| llamacpp-q4km (burst) | 32 | medium | 245 | 96 | 151 | 1,195 | 1,231 |
| llamacpp-q4km (burst) | 32 | long | 824 | 48 | 146 | 1,201 | 1,231 |
| llamacpp-q8 | 1 | short | 54 | 30 | 50 | 75 | 76 |
| llamacpp-q8 | 1 | medium | 245 | 12 | 47 | 121 | 124 |
| llamacpp-q8 | 1 | long | 824 | 6 | 61 | 300 | 375 |
| llamacpp-q8 | 2 | short | 54 | 30 | 71 | 88 | 100 |
| llamacpp-q8 | 2 | medium | 245 | 12 | 82 | 94 | 95 |
| llamacpp-q8 | 2 | long | 824 | 6 | 91 | 97 | 98 |
| llamacpp-q8 | 4 | short | 54 | 30 | 80 | 98 | 117 |
| llamacpp-q8 | 4 | medium | 245 | 12 | 81 | 102 | 106 |
| llamacpp-q8 | 4 | long | 824 | 6 | 85 | 100 | 103 |
| llamacpp-q8 | 8 | short | 54 | 60 | 87 | 102 | 131 |
| llamacpp-q8 | 8 | medium | 245 | 24 | 88 | 123 | 140 |
| llamacpp-q8 | 8 | long | 824 | 12 | 92 | 110 | 113 |
| llamacpp-q8 | 12 | short | 54 | 90 | 93 | 134 | 149 |
| llamacpp-q8 | 12 | medium | 245 | 36 | 100 | 119 | 119 |
| llamacpp-q8 | 12 | long | 824 | 18 | 93 | 118 | 137 |
| llamacpp-q8 | 16 | short | 54 | 120 | 103 | 136 | 250 |
| llamacpp-q8 | 16 | medium | 245 | 48 | 103 | 217 | 252 |
| llamacpp-q8 | 16 | long | 824 | 24 | 99 | 139 | 148 |
| llamacpp-q8 (burst) | 1 | short | 54 | 30 | 46 | 77 | 81 |
| llamacpp-q8 (burst) | 1 | medium | 245 | 12 | 46 | 51 | 52 |
| llamacpp-q8 (burst) | 1 | long | 824 | 6 | 61 | 65 | 66 |
| llamacpp-q8 (burst) | 2 | short | 54 | 30 | 69 | 83 | 87 |
| llamacpp-q8 (burst) | 2 | medium | 245 | 12 | 89 | 102 | 104 |
| llamacpp-q8 (burst) | 2 | long | 824 | 6 | 83 | 90 | 91 |
| llamacpp-q8 (burst) | 4 | short | 54 | 30 | 84 | 98 | 100 |
| llamacpp-q8 (burst) | 4 | medium | 245 | 12 | 85 | 101 | 101 |
| llamacpp-q8 (burst) | 4 | long | 824 | 6 | 82 | 91 | 91 |
| llamacpp-q8 (burst) | 8 | short | 54 | 60 | 90 | 191 | 203 |
| llamacpp-q8 (burst) | 8 | medium | 245 | 24 | 106 | 194 | 200 |
| llamacpp-q8 (burst) | 8 | long | 824 | 12 | 143 | 195 | 200 |
| llamacpp-q8 (burst) | 12 | short | 54 | 90 | 103 | 309 | 326 |
| llamacpp-q8 (burst) | 12 | medium | 245 | 36 | 110 | 318 | 328 |
| llamacpp-q8 (burst) | 12 | long | 824 | 18 | 137 | 319 | 326 |
| llamacpp-q8 (burst) | 16 | short | 54 | 120 | 117 | 509 | 529 |
| llamacpp-q8 (burst) | 16 | medium | 245 | 48 | 150 | 517 | 528 |
| llamacpp-q8 (burst) | 16 | long | 824 | 24 | 129 | 520 | 526 |

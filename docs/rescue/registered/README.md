# rescue compared with #49

Paired simulation against `21d409b96debd3a47efc94b003e87c80b5102cd2` with clean reference `pulse-registered-v1`. Values read #49 (A) → trial (B). Every scored interval counts, including gaps and missing pictures. The original one-line phase tolerance applies without image realignment.

Fast controls covered 4,320 intervals with 0 differences and 0 active blocks. The comparison includes pixels, lock and sample timing, excluding host execution time. Both paths reported zero row hold. Physical glass-to-glass latency remains unmeasured.

## Outages across each dataset

Usability requires a valid interval and luma MAE below 25. An event is a contiguous run of misses within one replay. A miss at the start counts as an event. Longest is measured in intervals. Splitting a long outage can increase event count even when missed time falls. Percentages show reductions from #49. Negative values mean more failures.

| Dataset | Mode | Intervals | Missed | Events | Longest | Rescued | New misses | Detail gained / lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rescue-weak | NTSC 10 MHz | 1536 | 608 → 241 (60.4%) | 52 → 43 (17.3%) | 16 → 16 | 367 | 0 | 66 / 31 |
| rescue-weak | NTSC 20 MHz | 1536 | 638 → 352 (44.8%) | 66 → 55 (16.7%) | 16 → 16 | 287 | 1 | 75 / 12 |
| rescue-weak | PAL 10 MHz | 1536 | 728 → 260 (64.3%) | 63 → 48 (23.8%) | 16 → 16 | 468 | 0 | 178 / 12 |
| rescue-weak | PAL 20 MHz | 1536 | 691 → 360 (47.9%) | 72 → 54 (25.0%) | 16 → 16 | 333 | 2 | 328 / 1 |
| rescue-confirm | NTSC 10 MHz | 1152 | 496 → 191 (61.5%) | 38 → 13 (65.8%) | 16 → 16 | 305 | 0 | 20 / 5 |
| rescue-confirm | NTSC 20 MHz | 1152 | 515 → 194 (62.3%) | 44 → 14 (68.2%) | 16 → 16 | 321 | 0 | 76 / 0 |
| rescue-confirm | PAL 10 MHz | 1152 | 558 → 184 (67.0%) | 63 → 16 (74.6%) | 16 → 16 | 374 | 0 | 213 / 0 |
| rescue-confirm | PAL 20 MHz | 1152 | 598 → 193 (67.7%) | 54 → 13 (75.9%) | 16 → 16 | 405 | 0 | 211 / 0 |
| rescue-flight | NTSC 10 MHz | 864 | 14 → 13 (7.1%) | 7 → 6 (14.3%) | 3 → 3 | 1 | 0 | 0 / 0 |
| rescue-flight | NTSC 20 MHz | 864 | 10 → 10 (0.0%) | 7 → 7 (0.0%) | 2 → 2 | 0 | 0 | 1 / 0 |
| rescue-flight | PAL 10 MHz | 864 | 35 → 14 (60.0%) | 28 → 8 (71.4%) | 3 → 3 | 21 | 0 | 242 / 1 |
| rescue-flight | PAL 20 MHz | 864 | 16 → 12 (25.0%) | 9 → 5 (44.4%) | 5 → 5 | 4 | 0 | 263 / 0 |
| rescue-nominal | NTSC 10 MHz | 360 | 2 → 2 (0.0%) | 2 → 2 (0.0%) | 1 → 1 | 0 | 0 | 0 / 0 |
| rescue-nominal | NTSC 20 MHz | 360 | 2 → 2 (0.0%) | 2 → 2 (0.0%) | 1 → 1 | 0 | 0 | 0 / 0 |
| rescue-nominal | PAL 10 MHz | 360 | 29 → 2 (93.1%) | 23 → 2 (91.3%) | 4 → 1 | 27 | 0 | 143 / 0 |
| rescue-nominal | PAL 20 MHz | 360 | 17 → 2 (88.2%) | 14 → 2 (85.7%) | 4 → 1 | 15 | 0 | 147 / 0 |
| rescue-fade | NTSC 10 MHz | 1008 | 234 → 234 (0.0%) | 21 → 21 (0.0%) | 14 → 14 | 0 | 0 | 0 / 0 |
| rescue-fade | NTSC 20 MHz | 1008 | 287 → 287 (0.0%) | 38 → 38 (0.0%) | 14 → 14 | 0 | 0 | 0 / 0 |
| rescue-fade | PAL 10 MHz | 1008 | 310 → 310 (0.0%) | 56 → 56 (0.0%) | 14 → 14 | 0 | 0 | 0 / 0 |
| rescue-fade | PAL 20 MHz | 1008 | 332 → 332 (0.0%) | 33 → 33 (0.0%) | 14 → 14 | 0 | 0 | 0 / 0 |
| rescue-handoff | NTSC 10 MHz | 320 | 100 → 14 (86.0%) | 20 → 10 (50.0%) | 16 → 3 | 86 | 0 | 15 / 0 |
| rescue-handoff | NTSC 20 MHz | 320 | 105 → 41 (61.0%) | 23 → 7 (69.6%) | 16 → 11 | 64 | 0 | 17 / 1 |
| rescue-handoff | PAL 10 MHz | 320 | 162 → 26 (84.0%) | 23 → 15 (34.8%) | 16 → 4 | 136 | 0 | 78 / 0 |
| rescue-handoff | PAL 20 MHz | 320 | 160 → 45 (71.9%) | 21 → 7 (66.7%) | 16 → 11 | 115 | 0 | 57 / 0 |
| rescue-serial | NTSC 10 MHz | 216 | 72 → 24 (66.7%) | 3 → 1 (66.7%) | 24 → 24 | 48 | 0 | 6 / 1 |
| rescue-serial | NTSC 20 MHz | 216 | 73 → 32 (56.2%) | 4 → 8 (-100.0%) | 24 → 24 | 41 | 0 | 8 / 0 |
| rescue-serial | PAL 10 MHz | 216 | 80 → 28 (65.0%) | 9 → 3 (66.7%) | 24 → 24 | 52 | 0 | 50 / 0 |
| rescue-serial | PAL 20 MHz | 216 | 74 → 34 (54.1%) | 4 → 8 (-100.0%) | 24 → 24 | 40 | 0 | 13 / 0 |

Detail requires usability, luma MAE below 10, wire retention ≥75% and OSD retention ≥90%. See [outages.csv](outages.csv) for per-scene rates and [points.csv](points.csv) for every CNR. A blank percentage reduction means zero baseline failures. Totals reflect this test mix.

## 90% usability threshold

The first passing CNR sustained at all higher sampled levels is reported in dB. Bounds indicate censoring. A pass followed by a failure marks a reversal. Gains are omitted for either case. Grid bounds assume a single crossing between adjacent levels. They do not measure statistical uncertainty. Intervals from one flight are correlated. See [crossings.csv](crossings.csv) for the separate detail threshold.

| Dataset | Mode | Scene | Levels × intervals | CNR | Gain | Grid bounds | Reversal |
|---|---|---|---:|---:|---:|---:|---|
| rescue-weak | NTSC 10 MHz | mixed | 12 × 64 | 1 → -1 | 2 | (1, 3) | — |
| rescue-weak | NTSC 10 MHz | steady | 12 × 64 | 1 → -2 | 3 | (2, 4) | — |
| rescue-weak | NTSC 20 MHz | mixed | 12 × 64 | 2 → 1 | 1 | (0, 2) | — |
| rescue-weak | NTSC 20 MHz | steady | 12 × 64 | 4 → -2 | — | — | A |
| rescue-weak | PAL 10 MHz | mixed | 12 × 64 | 2 → -1 | 3 | (2, 4) | — |
| rescue-weak | PAL 10 MHz | steady | 12 × 64 | 2 → -2 | 4 | (3, 5) | — |
| rescue-weak | PAL 20 MHz | mixed | 12 × 64 | >12 → 1 | — | — | A |
| rescue-weak | PAL 20 MHz | steady | 12 × 64 | 3 → -2 | 5 | (4, 6) | — |
| rescue-confirm | NTSC 10 MHz | steady | 12 × 96 | 1 → -2 | 3 | (2, 4) | — |
| rescue-confirm | NTSC 20 MHz | steady | 12 × 96 | 2 → -2 | 4 | (3, 5) | — |
| rescue-confirm | PAL 10 MHz | steady | 12 × 96 | 12 → -2 | — | — | A |
| rescue-confirm | PAL 20 MHz | steady | 12 × 96 | 3 → -2 | 5 | (4, 6) | — |
| rescue-fade | NTSC 10 MHz | fast | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 10 MHz | fast600 | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 10 MHz | moving | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 10 MHz | onset | 6 × 42 | 0 → 0 | 0 | (-3, 3) | — |
| rescue-fade | NTSC 20 MHz | fast | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 20 MHz | fast600 | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 20 MHz | moving | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | NTSC 20 MHz | onset | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 10 MHz | fast | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 10 MHz | fast600 | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 10 MHz | moving | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 10 MHz | onset | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 20 MHz | fast | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 20 MHz | fast600 | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 20 MHz | moving | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-fade | PAL 20 MHz | onset | 6 × 42 | 2 → 2 | 0 | (-2, 2) | — |
| rescue-handoff | NTSC 10 MHz | handoff | 5 × 64 | >24 → 2 | — | — | — |
| rescue-handoff | NTSC 20 MHz | handoff | 5 × 64 | >24 → 2 | — | — | — |
| rescue-handoff | PAL 10 MHz | handoff | 5 × 64 | >24 → 2 | — | — | — |
| rescue-handoff | PAL 20 MHz | handoff | 5 × 64 | >24 → 2 | — | — | — |
| rescue-serial | NTSC 10 MHz | fast600 | 3 × 24 | 2 → 2 | 0 | (-3, 3) | — |
| rescue-serial | NTSC 10 MHz | mixed | 3 × 24 | 2 → <=-1 | — | — | — |
| rescue-serial | NTSC 10 MHz | steady | 3 × 24 | 2 → <=-1 | — | — | — |
| rescue-serial | NTSC 20 MHz | fast600 | 3 × 24 | 2 → 2 | 0 | (-3, 3) | — |
| rescue-serial | NTSC 20 MHz | mixed | 3 × 24 | 2 → 2 | 0 | (-3, 3) | — |
| rescue-serial | NTSC 20 MHz | steady | 3 × 24 | 2 → <=-1 | — | — | — |
| rescue-serial | PAL 10 MHz | fast600 | 3 × 24 | 7 → 7 | 0 | (-5, 5) | — |
| rescue-serial | PAL 10 MHz | mixed | 3 × 24 | 2 → <=-1 | — | — | — |
| rescue-serial | PAL 10 MHz | steady | 3 × 24 | >7 → <=-1 | — | — | A |
| rescue-serial | PAL 20 MHz | fast600 | 3 × 24 | 2 → 2 | 0 | (-3, 3) | — |
| rescue-serial | PAL 20 MHz | mixed | 3 × 24 | 2 → 2 | 0 | (-3, 3) | — |
| rescue-serial | PAL 20 MHz | steady | 3 × 24 | 2 → <=-1 | — | — | — |

# rescue compared with #49

Paired simulation against `21d409b96debd3a47efc94b003e87c80b5102cd2` with clean reference `upstream`. Values read #49 (A) → trial (B). Every scored interval counts, including gaps and missing pictures. The original one-line phase tolerance applies without image realignment.

No fast controls were scored. Both paths reported zero row hold. Physical glass-to-glass latency remains unmeasured.

## Outages across each dataset

Usability requires a valid interval and luma MAE below 25. An event is a contiguous run of misses within one replay. A miss at the start counts as an event. Longest is measured in intervals. Splitting a long outage can increase event count even when missed time falls. Percentages show reductions from #49. Negative values mean more failures.

| Dataset | Mode | Intervals | Missed | Events | Longest | Rescued | New misses | Detail gained / lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rescue-original | NTSC 10 MHz | 704 | 236 → 61 (74.2%) | 21 → 20 (4.8%) | 16 → 16 | 175 | 0 | 37 / 18 |
| rescue-original | NTSC 20 MHz | 704 | 257 → 116 (54.9%) | 37 → 30 (18.9%) | 16 → 16 | 142 | 1 | 39 / 7 |
| rescue-original | PAL 10 MHz | 704 | 587 → 297 (49.4%) | 85 → 128 (-50.6%) | 16 → 16 | 303 | 13 | 0 / 22 |
| rescue-original | PAL 20 MHz | 704 | 540 → 423 (21.7%) | 74 → 80 (-8.1%) | 16 → 16 | 133 | 16 | 0 / 71 |

Detail requires usability, luma MAE below 10, wire retention ≥75% and OSD retention ≥90%. See [outages.csv](outages.csv) for per-scene rates and [points.csv](points.csv) for every CNR. A blank percentage reduction means zero baseline failures. Totals reflect this test mix.

## 90% usability threshold

The first passing CNR sustained at all higher sampled levels is reported in dB. Bounds indicate censoring. A pass followed by a failure marks a reversal. Gains are omitted for either case. Grid bounds assume a single crossing between adjacent levels. They do not measure statistical uncertainty. Intervals from one flight are correlated. See [crossings.csv](crossings.csv) for the separate detail threshold.

| Dataset | Mode | Scene | Levels × intervals | CNR | Gain | Grid bounds | Reversal |
|---|---|---|---:|---:|---:|---:|---|
| rescue-original | NTSC 10 MHz | mixed | 11 × 32 | 1 → -1 | 2 | (1, 3) | — |
| rescue-original | NTSC 10 MHz | steady | 11 × 32 | 1 → -2 | 3 | (2, 4) | — |
| rescue-original | NTSC 20 MHz | mixed | 11 × 32 | 2 → 1 | 1 | (0, 2) | — |
| rescue-original | NTSC 20 MHz | steady | 11 × 32 | 4 → -2 | — | — | A |
| rescue-original | PAL 10 MHz | mixed | 11 × 32 | 12 → >12 | — | — | — |
| rescue-original | PAL 10 MHz | steady | 11 × 32 | >12 → >12 | — | — | B |
| rescue-original | PAL 20 MHz | mixed | 11 × 32 | 12 → 12 | 0 | (-4, 4) | — |
| rescue-original | PAL 20 MHz | steady | 11 × 32 | 8 → 8 | — | — | B |

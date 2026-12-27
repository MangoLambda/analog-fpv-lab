# rescue compared with #49

Paired simulation against `21d409b96debd3a47efc94b003e87c80b5102cd2` with clean reference `pulse-registered-v1`. Values read #49 (A) → trial (B). Every scored interval counts, including gaps and missing pictures. The original one-line phase tolerance applies without image realignment.

No fast controls were scored. Both paths reported zero row hold. Physical glass-to-glass latency remains unmeasured.

## Outages across each dataset

Usability requires a valid interval and luma MAE below 25. An event is a contiguous run of misses within one replay. A miss at the start counts as an event. Longest is measured in intervals. Splitting a long outage can increase event count even when missed time falls. Percentages show reductions from #49. Negative values mean more failures.

| Dataset | Mode | Intervals | Missed | Events | Longest | Rescued | New misses | Detail gained / lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| pooled | NTSC 10 MHz | 1920 | 825 → 315 (61.8%) | 65 → 24 (63.1%) | 16 → 16 | 510 | 0 | 31 / 10 |
| pooled | NTSC 20 MHz | 1920 | 844 → 323 (61.7%) | 73 → 23 (68.5%) | 16 → 16 | 521 | 0 | 121 / 0 |
| pooled | PAL 10 MHz | 1920 | 930 → 309 (66.8%) | 91 → 27 (70.3%) | 16 → 16 | 621 | 0 | 290 / 0 |
| pooled | PAL 20 MHz | 1920 | 948 → 322 (66.0%) | 84 → 22 (73.8%) | 16 → 16 | 626 | 0 | 459 / 0 |

Detail requires usability, luma MAE below 10, wire retention ≥75% and OSD retention ≥90%. See [outages.csv](outages.csv) for per-scene rates and [points.csv](points.csv) for every CNR. A blank percentage reduction means zero baseline failures. Totals reflect this test mix.

## 90% usability threshold

The first passing CNR sustained at all higher sampled levels is reported in dB. Bounds indicate censoring. A pass followed by a failure marks a reversal. Gains are omitted for either case. Grid bounds assume a single crossing between adjacent levels. They do not measure statistical uncertainty. Intervals from one flight are correlated. See [crossings.csv](crossings.csv) for the separate detail threshold.

| Dataset | Mode | Scene | Levels × intervals | CNR | Gain | Grid bounds | Reversal |
|---|---|---|---:|---:|---:|---:|---|
| pooled | NTSC 10 MHz | steady | 12 × 160 | 1 → -2 | 3 | (2, 4) | — |
| pooled | NTSC 20 MHz | steady | 12 × 160 | 2 → -2 | 4 | (3, 5) | — |
| pooled | PAL 10 MHz | steady | 12 × 160 | 2 → -2 | 4 | (3, 5) | — |
| pooled | PAL 20 MHz | steady | 12 × 160 | 3 → -2 | 5 | (4, 6) | — |

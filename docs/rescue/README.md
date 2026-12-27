# Weak signal recovery against #49

**The pooled steady-signal tests met both numerical targets in all four modes. Echoes and burst interference still caused more separate interruptions than #49.** The [receiver](../../simulator/experiments/rescue/) remains an opt-in PC experiment. All RF inputs here are simulated. There are no goggles measurements.

In Analog FPV Lab, open **Benchmark settings → Explore recorded benchmark results → Sensitivity with corrected PAL timing**. Switch between `steady` and `mixed`, then compare usable reception and fine detail. [Raw paired sweep rows](../../simulator/lab/evidence/rescue.csv) include the seed and a digest of the #49 observations for each run.

## Steady reception

Each mode has 1,920 scored intervals across 10 seeds and 12 nominal CNR values. Lower CNR at the 90% usability threshold is better. The gain is the difference between the two sampled thresholds, with about one grid step of resolution. Event reductions compare the same set of replays, including those that never acquired.

| Mode | #49 → recovery threshold | Gain | Outage events | Fewer events | Unusable intervals | Fewer misses |
|---|---:|---:|---:|---:|---:|---:|
| NTSC 10 MHz | +1 → −2 dB | 3 dB | 65 → 24 | 63.1% | 825 → 315 | 61.8% |
| NTSC 20 MHz | +2 → −2 dB | 4 dB | 73 → 23 | 68.5% | 844 → 323 | 61.7% |
| PAL 10 MHz | +2 → −2 dB | 4 dB | 91 → 27 | 70.3% | 930 → 309 | 66.8% |
| PAL 20 MHz | +3 → −2 dB | 5 dB | 84 → 22 | 73.8% | 948 → 322 | 66.0% |

The [pooled result](pooled/README.md) combines an initial four-seed sweep and six additional independent seeds. I added the confirmation sweep after seeing the initial NTSC 20 MHz reversal. Both sets used the same receiver settings. [Separate results](registered/README.md) show a reversal for #49 at NTSC 20 MHz in the first set and PAL 10 MHz in the second. Neither individual set establishes all four gains. Pooling gave monotonic pass/fail decisions at 90%. Grid bounds for the four gains are 2–4, 3–5, 3–5 and 4–6 dB. These are sampling bounds. Nearby fields within a replay are correlated.

No previously usable steady interval became unusable. The longest dropout still spanned an entire 16-interval run at the weakest signals. Usability and detail differed. NTSC's 90% fine-detail threshold stayed at 4 dB at both widths. At NTSC 10 MHz the trial gained 31 detailed intervals and lost 10. See [detail thresholds](pooled/crossings.csv) and [per-level counts](pooled/points.csv).

## Echo plus adjacent interference

The mixed sweep used a 60% echo and a 95% burst interferer. It covers four seeds and 768 intervals per mode. The output was usable more often, but it switched between usable and unusable more frequently.

| Mode | Gain at 90% | Missed intervals | Events | New misses |
|---|---:|---:|---:|---:|
| NTSC 10 MHz | 2 dB | 279 → 117 | 25 → 32 | 0 |
| NTSC 20 MHz | 1 dB | 309 → 223 | 37 → 46 | 1 |
| PAL 10 MHz | 3 dB | 356 → 135 | 35 → 37 | 0 |
| PAL 20 MHz | unresolved | 341 → 231 | 42 → 45 | 2 |

The PAL 20 MHz baseline had passed earlier levels and fell below 90% again at the upper boundary. The [mixed results](registered/outages.csv) also show detail losses. The next question is how to stabilize reception around the FM threshold without hiding losses behind a frame hold.

## Fading, flights and signal recovery

- [Dedicated fast controls](fade.csv) covered 150 and 600 Hz fading, a moving interferer and clean-to-fast onset. All 4,032 observations matched #49, including failed intervals. Another 288 [single-worker controls](serial.csv) and 512 [natural video controls](video.csv) matched. No RF correction or additional sync or row processing was enabled in these controls. These 4,832 intervals establish parity on the tested inputs only.
- [Weak-to-fast transition](handoff.csv) starts with a stationary 0 dB signal. The paths already have different decoder histories when fading begins. Across 1,280 intervals the candidate recovered 401 previously missed intervals and lost no usable intervals. One fine-detail interval was lost at NTSC 20 MHz, 5 dB, seed 1337, interval 15. Luma error went from 9.9504 to 10.0002. Both paths had eight detailed intervals in that run. The trial's additional stages had already disengaged. This separate stress test is excluded from the exact-parity count.
- [Continuous flights](flight.csv) covered 32 runs of 108 intervals through open, forest, urban and racing profiles. Misses fell from 75 to 49, and events from 51 to 26. There were no new misses. NTSC 20 MHz had unchanged availability. PAL 10 MHz lost one strict-detail interval. The longest outage in each mode was unchanged.
- [Signal interruption and gap controls](nominal.csv) kept the gap invalid. After a three-interval deep drop, return to two consecutive usable intervals took one interval in all eight trial runs. Two baseline PAL runs took three. These are signal interruption tests in software.
- [Acadia video](video.csv) uses the bundled landscape clip with synthetic RF. At −1 dB steady the receiver recovered 127/128 usable intervals against 0/128 for #49. Mixed at 0 dB went from 38 to 108/128.

## What contributes

The [ablation](ablation.csv) uses the same two seeds, both scenes, both standards and widths at −2, 0 and +2 dB. Each variant checks the upstream observation digest. The full build also rechecks the archived trial scores.

| Receiver | Usable / 768 | Detailed / 768 |
|---|---:|---:|
| #49 | 304 | 1 |
| Full | 679 | 54 |
| Without weak-signal FM filtering and discriminator | 324 | 10 |
| Without picture reconstruction | 509 | 4 |
| Without vertical timing correction | 672 | 54 |
| Without the extra four-arm phase vote | 675 | 104 |

The FM stage produced most of the usability benefit. Removing the raw-arm vote cost four usable intervals but improved fine detail by 50 on steady +2 dB. The recovery preset prioritizes low-CNR usability. This tradeoff warrants a further test of reducing that vote at higher confidence. The contribution of individual spatial correctors is measured separately in the [unified experiments](../unified/README.md).

## Scoring and PAL timing

A usable interval must have a fresh field, both locks, the expected height, matching field time and phase within one line, no gap and mean absolute luma error below 25. Detail also requires luma error below 10, wire retention of at least 75% and OSD retention of at least 90%. One event is a contiguous run of missed intervals, including an initial miss. An event never spans separate replays. The 90% crossing requires a pass at every higher sampled CNR. Reversals and thresholds outside the grid are flagged.

The [independent clean clock check](registration.csv) compared decoded field phase with the transmitter sample count at zero ppm. The original clean PAL decoder ran 0.986 and 0.990 line early. Checking the broad sync pulse train reduced the maximum absolute error across the four modes to 0.0144 line. NTSC timing stayed identical. The diagnostic scoring build applies this pulse check to the clean reference for **both** A and B. Only B has the receiver changes. There is no image shift, best-match search, truth input to either receiver, or change to the validity tolerance.

[Original scoring](original/README.md) is retained separately for 176 additional pairs with two seeds. Its PAL thresholds are inconsistent or outside the grid and do not support the pooled PAL gains. The native UI benchmark still uses the upstream clean path. The archived registered sweep is labelled separately. Use the registered results for the clock-checked synthetic setup only.

## Processing cost

The [serial timing runs](serial.csv) used one worker over 121,392 RF pieces. No new input piece, row or field of buffering was added. The RF estimator can inspect the current piece. It keeps the baseline three-sample channel filter centre. On the steady −1 dB case the candidate's RF means were 56.1, 61.3, 56.4 and 62.3 µs in table order. The largest mean RF increase across serial runs was 28.8 µs. The separate downstream mean row change ranged from −45.06 to +0.10 µs across these runs. Differing lock and output histories affect those averages.

The highest per-run RF p99 was 106.9 µs against 131.25 µs for a full piece. Individual times exceeded this budget, including a 1.263 ms peak in a bypassed fast-fade control. The largest active-run peak was 265.8 µs. The downstream timing model excludes RF. These are host observations and cannot establish a hard real-time bound, actual glass-to-glass latency, range or CEVA throughput.

## Reproduce from the repository root

Use Linux or WSL with the pinned submodule and choose fresh output directories. The registered and original reports check the same #49 combiner digest. The ablation uses a subset of the first sweep. The single-worker timings should run without competing jobs.

```sh
mkdir -p out
sweep=simulator/experiments/rescue/sweep.py
python3 simulator/experiments/rescue/registration.py
python3 "$sweep" --out out/rescue-weak --keep-fields \
  --scenes steady mixed --cnr -4 -3 -2 -1 0 1 2 3 4 5 8 12 --seeds 92357 48131 70663 8971 --fields 16 --warmup 12 --jobs 9
python3 "$sweep" --out out/rescue-fade --keep-fields \
  --scenes fast fast600 moving onset --cnr -3 0 2 6 15 30 --seeds 7883 24179 59407 --fields 14 --warmup 14 --jobs 6 --require-parity
python3 "$sweep" --out out/rescue-flight --keep-fields \
  --scenes flight-open flight-forest flight-urban flight-race --nominal --seeds 60433 79241 --fields 108 --warmup 12 --jobs 9
python3 "$sweep" --out out/rescue-handoff --keep-fields \
  --scenes handoff --cnr -1 2 5 12 24 --seeds 1337 6607 8903 44647 --fields 16 --warmup 12 --jobs 6
python3 "$sweep" --out out/rescue-nominal --keep-fields \
  --scenes unequal burst long echo mixed aligned clicks gap return --nominal --seeds 7801 51473 --fields 20 --warmup 12 --jobs 8
python3 simulator/lab/sensitivity.py --trials rescue --out out/rescue-original --keep-fields \
  --scenes steady mixed --cnr -3 -2 -1 0 1 2 3 4 5 8 12 --seeds 92357 48131 --fields 16 --warmup 12 --jobs 6
python3 "$sweep" --out out/rescue-serial --keep-fields \
  --scenes steady mixed fast600 --cnr -1 2 7 --seeds 55343 --fields 24 --warmup 12 --jobs 1 --require-parity
python3 "$sweep" --out out/rescue-confirm --keep-fields \
  --scenes steady --cnr -4 -3 -2 -1 0 1 2 3 4 5 8 12 --seeds 68363 99233 55049 33029 21503 12421 --fields 16 --warmup 12 --jobs 6
python3 simulator/lab/rescue_report.py out/rescue-weak out/rescue-confirm --pool-scene steady --out out/pooled
python3 simulator/lab/rescue_report.py out/rescue-weak out/rescue-confirm out/rescue-flight out/rescue-nominal \
  out/rescue-fade out/rescue-handoff out/rescue-serial --out out/registered --require-parity
python3 simulator/lab/rescue_report.py out/rescue-original --out out/original
python3 simulator/experiments/rescue/ablate.py --out out/components.csv
python3 simulator/experiments/rescue/video.py --out out/video.csv
python3 simulator/lab/sensitivity_report.py simulator/lab/evidence/rescue.csv --out out/sensitivity.html
```

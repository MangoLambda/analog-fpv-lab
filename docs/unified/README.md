# Four-antenna joint reception against #49

[Unified adaptive receiver](../../simulator/experiments/unified/) is an opt-in PC experiment. It runs MRC, two-band frequency-selective MRC, loaded MVDR and a blind Wiener MMSE fit on the same IQ piece when the channel qualifies. It combines their coefficients before one extra filtering pass. Other pieces can use a subset or keep #49. The original CP combiner and gain controller remain available throughout.

**The most useful gains were on NTSC with interference or short echoes.** The fast-fade controls triggered no corrections. PAL and continuous flight replays gave little reason to replace the baseline. The runs are synthetic and cannot establish usable range or on-device latency.

## See the four methods working together

Open **Benchmark settings → Explore recorded benchmark results → Four combiners**. Choose `mixed`, NTSC, 20 MHz. Scroll to **Combiner activity** to see which seeds activated each method. The results are also available as [paired CSV](../../simulator/lab/evidence/joint-nominal.csv).

The nominal matrix covers 18 scenarios and four seeds at each setting. **785 of 647,424 scored pieces** included all four contributions. For a joint count, removing any of the three corrections with the other coefficients fixed has to change at least one rounded coefficient in that same filter. MRC always supplies the reference and direct path. The individual counts overlap. Fits include rejected proposals.

| Mode | Scored pieces | Four fits | FS-MRC | MVDR | MMSE | Joint | Valid intervals on both paths |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NTSC 10 MHz | 147,456 | 7,929 | 3,942 | 121 | 3,970 | 93 | 1,144 / 1,152 |
| NTSC 20 MHz | 147,456 | 6,955 | 2,891 | 247 | 2,903 | 235 | 1,144 / 1,152 |
| PAL 10 MHz | 176,256 | 897 | 35 | 42 | 42 | 35 | 845 / 1,152 |
| PAL 20 MHz | 176,256 | 2,993 | 422 | 431 | 431 | 422 | 1,031 / 1,152 |

The direct sum goes out during direction qualification, after an abrupt change, and when the adaptive fit fails its confidence test. The narrow PAL path requires a longer acquisition history after a one-interval loss during development. A sustained short-echo check prevents brief reflections from enabling a filter that cannot handle their delay. The separate FM impulse repair runs on eligible NTSC pieces with no spatial correction. The main comparisons score the entire receiver.

## Performance on new seeds

The [holdout set](../../simulator/lab/evidence/joint-holdout.csv) uses four seeds not used to select the final guard, 12 warmup fields and 20 scored intervals each. Large errors count pixels more than 64 luma codes from clean per matched interval. The table weights each run by its matched interval count. The absolute values matter, particularly for the small 10 MHz NTSC burst baseline.

| Scenario | Mode | Matched | Large errors #49 → unified | Fewer large errors | Mean luma error #49 → unified |
| --- | --- | ---: | ---: | ---: | ---: |
| Echo + interferer | NTSC 10 MHz | 80/80 | 3,305.79 → 3,135.81 | 5.14% | 4.517 → 4.443 |
| Echo + interferer | NTSC 20 MHz | 80/80 | 3,965.45 → 3,912.98 | 1.32% | 5.229 → 5.190 |
| Echo + interferer | PAL 10 MHz | 80/80 | 3,163.63 → 3,163.50 | <0.01% | 4.556 → 4.552 |
| Echo + interferer | PAL 20 MHz | 73/80 | 21,978.89 → 21,913.43 | 0.30% | 6.880 → 6.848 |
| Adjacent bursts | NTSC 10 MHz | 80/80 | 0.90 → 0.78 | 13.89% | 5.328 → 5.318 |
| Adjacent bursts | NTSC 20 MHz | 80/80 | 35.41 → 30.85 | 12.88% | 5.850 → 5.816 |
| Adjacent bursts | PAL 10 MHz | 69/80 | 12,462.06 → 12,464.70 | −0.02% | 6.833 → 6.832 |
| Adjacent bursts | PAL 20 MHz | 79/80 | 18,977.17 → 18,960.00 | 0.09% | 7.584 → 7.566 |

With short echoes alone, large errors fell by 4.86% at NTSC 10 MHz and 0.70% at 20 MHz. The impulse-only cases improved by 5.07% and 58.47% respectively, from the separate FM repair stage. On long echoes the receiver mostly retained the original sum.

**Lock and detail still constrain deployment.** The nominal matrix preserved valid counts but lost four intervals meeting the stricter detail criterion. On the new mixed PAL 20 MHz seed 72727, validity fell from 18 to 17 of 20. Both paths were already over half a line out on every valid interval. In separate burst controls, PAL 10 MHz seed 31415 went from 12 to 13 and PAL 20 MHz seed 91008 from 19 to 20. The matched error scores exclude failures, so these outcomes matter even when the average picture error improves.

## What earns its cost?

The [ablation runs](../../simulator/lab/evidence/joint-ablation.csv) use the same IQ per condition. Each variant omits one correction before the acceptance check. Its estimator and confidence tests still run. These numbers measure correction value, not how much CPU removing an estimator would save. Each NTSC row pools both widths and two seeds, 64 matched intervals per variant.

| Reduction in large errors versus #49 | Full | Omit FS-MRC | Omit MVDR | Omit MMSE |
| --- | ---: | ---: | ---: | ---: |
| Adjacent bursts | 31.9% | 31.9% | 1.1% | 27.1% |
| Short echo | 4.5% | 4.5% | 4.5% | 0.1% |
| Echo + interferer | 3.4% | 3.3% | 3.5% | 0.5% |

MVDR accounted for most of the burst reduction. The MMSE residual mattered most on echoes. FS-MRC changed coefficients, but its incremental effect in these small tests was marginal. These rows show why forcing all four on every block would be hard to justify.

## Fast fading, flight and sensitivity

- The [fast-fade stress set](../../simulator/lab/evidence/joint-fade.csv) covers 240 comparisons, including 150 and 600 Hz profiles, an interferer during motion, and a transition from clean reception into a fast fade. Five CNR settings span −2 to 36 dB. There were zero active corrections and zero changed pictures. Both paths passed validity on 2,491 of 3,360 intervals. Even the invalid intervals count toward the parity check.
- Including the nominal and serial controls, the fast tests covered **4,480 intervals**. The replay checked every field record, excluding only receiver label and host execution time. No picture, lock or validity change occurred. The nominal dropout and gap controls had the same return and validity counts. These are signal interruptions in software.
- The [16 continuous routes](../../simulator/lab/evidence/joint-routes.csv) matched #49 with no changed pictures across 2,304 intervals. On the shorter fresh-seed tests, 10 MHz NTSC seed 31415 changed a few urban and racing observations. The racing run retained all 20 valid and detail intervals, and mean Y error fell from 5.098 to 5.094. Large errors rose from 390.1 to 390.2 pixels per matched interval. The dedicated fast controls and the separate flight model answer different questions.
- The [CNR sweep](../../simulator/lab/evidence/joint-cnr.csv) compares steady reception, bursts and a mixed channel from 0 to 24 dB. The [90% usability and detail crossings](cnr-thresholds.csv) were unchanged on that grid. No sensitivity gain is established. [Fast-control thresholds](fade-thresholds.csv) are provided separately.

## Latency budget

Every comparison used zero added row hold. The receiver does not wait for an extra input piece, line or frame. Like #49, the estimator sees the current piece. Only the frozen filter is causal at sample granularity. Two stored past samples are history, with the undelayed direct path kept.

The [serial runs](../../simulator/lab/evidence/joint-timing.csv) use a single worker. Timing covers MRC through phase processing on each path. The downstream row model is separate and excludes RF work. All figures below are in microseconds for `mixed` on seed 1337.

| Mode | RF mean #49 → unified | Extra mean | RF p99 #49 → unified | Modeled downstream row Δ |
| --- | ---: | ---: | ---: | ---: |
| NTSC 10 MHz | 28.64 → 38.96 | +10.32 | 47.7 → 68.8 | −1.42 |
| NTSC 20 MHz | 33.97 → 41.21 | +7.24 | 54.4 → 79.2 | +0.83 |
| PAL 10 MHz | 27.82 → 28.29 | +0.47 | 40.9 → 41.1 | −0.98 |
| PAL 20 MHz | 33.79 → 34.43 | +0.64 | 51.6 → 53.7 | −1.50 |

Across 20 runs, the added mean RF cost was 0.12–10.32 µs and the downstream row delta ranged from −3.88 to +0.83 µs. A full 2,016-sample piece spans 131.25 µs at 15.36 MS/s. The worst unified run p99 was 79.2 µs, but host peaks reached 143.3 µs on B and 383.4 µs on A. Short pieces have smaller budgets. These measurements cannot guarantee a deadline on CEVA or unchanged physical glass-to-glass latency. Ignore timings from the parallel sweeps for capacity planning.

## Reproduce

Use a recursive clone, Linux or WSL, Python 3.10+ and a C11 compiler. Run from the repo root. Choose new output paths on reruns. The jobs setting affects host timing. Run the serial test by itself. The CNR settings describe the source before the channel model applies motion and reflections.

```sh
bench=simulator/lab/sensitivity.py
python3 "$bench" --out out/joint-nominal --trials unified \
  --scenes mixed burst echo long aligned steady unequal clicks fast fast600 moving onset gap return flight-open flight-forest flight-urban flight-race --nominal \
  --seeds 1337 6607 3179 8543 \
  --fields 16 --warmup 10 --jobs 8 --require-parity --keep-fields
python3 "$bench" --out out/joint-holdout --trials unified \
  --scenes mixed burst echo long clicks flight-urban flight-race --nominal \
  --seeds 31415 58981 72727 91008 \
  --fields 20 --warmup 12 --jobs 6 --keep-fields
python3 "$bench" --out out/joint-fade --trials unified \
  --scenes onset fast600 fast moving \
  --seeds 9210 38172 65400 --cnr -2 5 15 24 36 \
  --fields 14 --warmup 14 --jobs 7 --require-parity --keep-fields
python3 "$bench" --out out/joint-cnr --trials unified \
  --scenes mixed burst steady --cnr 0 4 8 12 16 20 24 \
  --seeds 5077 37927 \
  --fields 12 --warmup 12 --jobs 7 --keep-fields
python3 "$bench" --out out/joint-routes --trials unified \
  --scenes flight-open flight-forest flight-urban flight-race --nominal \
  --seeds 202612 \
  --fields 144 --warmup 12 --jobs 7 --keep-fields
python3 simulator/experiments/unified/ablate.py --out out/joint-ablation \
  --seeds 1337 6607 \
  --scenes mixed burst echo --warmup 10 \
  --fields 16 --jobs 7 --keep-fields
python3 "$bench" --out out/joint-timing --trials unified \
  --scenes mixed burst steady fast600 clicks --nominal \
  --seeds 1337 \
  --fields 24 --warmup 12 --jobs 1 --require-parity --keep-fields
python3 simulator/lab/sensitivity_report.py out/joint-nominal/pairs.csv --out out/joint.html
python3 simulator/lab/sensitivity_test.py
```

For a single input and an optional video comparison, follow the [trial instructions](../../simulator/experiments/unified/README.md). The [channel model](../../simulator/lab/rf/PROFILES.md) and [metric definitions](../flight/README.md#sensitivity) describe the assumptions. All benchmark data under [joint-*.csv](../../simulator/lab/evidence/) use upstream `21d409b96debd3a47efc94b003e87c80b5102cd2`. The sweep checks the normalized combining header. Ablations also require identical baseline field digests across builds.

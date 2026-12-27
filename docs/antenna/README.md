# Four-antenna reception against #49

**Use the guarded receiver for 20 MHz NTSC with separable adjacent interference.** It falls back to the original CP sum when evidence is weak or moving. For 10 MHz and PAL, keep #49. The unrestricted spatial and echo trials had regressions in those modes. This is a PC result on simulated RF. There is no demonstrated range increase in dB or distance.

## Independent test after fixing the policy

The [holdout](holdout.csv) uses 12 additional seeds, 3901 through 3912. Each comparison uses the moving NTSC chart, 20 MHz, 12 warmup fields, 36 scored intervals and full strength. All 1,728 intervals matched. A large error is one displayed pixel differing from the clean receiver by more than 64 luma codes. Counts are means per matched interval. Lower is better.

| Impairment | Matched | Large errors A to B | Reduction | Luma MAE A to B | Chroma MAE A to B |
|---|---:|---:|---:|---:|---:|
| Adjacent bursts, 10 dB CNR | 432/432 | 64.48 to 12.22 | 81.0% | 5.702 to 5.627 | 6.911 to 6.766 |
| Weaker carrier, bursts and echo, 6 dB CNR | 432/432 | 1762.98 to 1035.02 | 41.3% | 7.566 to 7.513 | 9.329 to 9.182 |
| 150 Hz fading with interference | 432/432 | 463.09 to 463.09 | 0% | 5.771 to 5.771 | 6.626 to 6.626 |
| Clean acquisition followed by fading and interference | 432/432 | 504.12 to 504.12 | 0% | 5.659 to 5.659 | 6.678 to 6.678 |

Large errors fell on 23 of 24 stationary or slowly moving interference runs. The remaining run (burst seed 3902) stayed identical. Seed 3906 in the weak case increased luma MAE from 7.546 to 7.572 despite fewer large errors. Treat the percentages as improvements in the tail of the error distribution. Mean picture errors improved much less. Samples from consecutive fields are correlated.

All 864 fast-fading intervals in the holdout produced identical Y and UV bytes with no correction blocks. Across the three quality sets, the guarded trial changed **zero of 3,360 fast-fading intervals**, including invalid ones. This is fallback behavior. It does not improve fast fades or establish parity on other channels.

## Which method to keep

A uses the original [#49](https://github.com/tinkerglass-org/tinkerglass-mod-analog/pull/49) `cp_mrc4_run` in `mod/hook/cp_mrc4.h` at `21d409b96debd3a47efc94b003e87c80b5102cd2`. B runs its own copy on the same impaired four-arm samples and can replace the combined bytes before channel filtering and phase extraction. Both use the same gain telemetry from the original sum. The clean reference has its own front end. Trials get the configured standard and bandwidth at reset. They receive no clean signal, propagation parameters, future blocks or decoder scores.

The [main matrix](matrix.csv) covers 16 cases, two standards, two bandwidths, three seeds and four methods. Each method scored 3,072 intervals. These seeds and the [eight-seed extension](extended.csv) informed the final policy. The main matrix records the final guarded receiver on those inputs. Independent evidence comes from the holdout above.

| B | Valid A to B | Paired | Runs with fewer valid intervals | Main finding |
|---|---:|---:|---:|---|
| [Covariance-aware MRC](../../simulator/experiments/covmrc/) | 2799 to 2804 | 2793 | 2 | Rank-one whitening came close to the full solve on the seeded interferer. |
| [Regularized MVDR / MMSE direction](../../simulator/experiments/mvdr/) | 2799 to 2802 | 2792 | 3 | Good spatial rejection on wide NTSC. Unrestricted nulling can move PAL sync or lose lock. |
| [Frequency-selective MRC](../../simulator/experiments/fsmrc/) | 2799 to 2797 | 2794 | 3 | 10 MHz NTSC short echoes improved from 2719 to 2211 large errors, 48/48 matched. PAL lost fields. |
| [Guarded MVDR](../../simulator/experiments/adaptive/) | 2799 to 2800 | 2799 | 0 | All nine changed runs reduced large errors. The remaining 183 runs kept every picture identical. |

The full solve and the corresponding single-source linear MMSE model give one weight direction up to gain. The experiment uses a blind centre-direction estimate and an edge-covariance proxy. It does not estimate a supervised channel from the clean waveform. The frequency-selective trial uses four causal eight-tap corrections trained by constant-envelope error. Training affects later blocks. Its cost and PAL regressions keep it out of the guarded path.

### Why the restrictions matter

- A 10 MHz PAL development case (`near`, seed 517, 10 warmup, 16 scored) lost eight of 16 valid intervals with unrestricted MVDR. At 20 MHz PAL, burst seed 505 in the extension kept 36/36 valid while large errors rose from 127 to 29,117 pixels per interval. A shift near one line can pass the lab's lock tolerance. The eight-seed PAL burst mean rose 19.5% even though seven seeds improved.
- A combined spatial and tap prototype also lost fields in moving echoes. Checking the longer steering history before accepting tap training stopped that failure in these tests. The guarded trial applies no taps. It requires both stable recent weights and agreement with the current centre direction before allowing a null.
- In the main matrix, the guarded 20 MHz NTSC gap case had 45/48 paired intervals. The intentional gaps were excluded on both sides. Large errors fell from 48.24 to 13.38 on those pairs. At 10 MHz and on PAL it always kept the upstream sum.
- On the included Acadia clip through synthetic NTSC RF, the guarded 20 MHz burst demo (seed 1337) matched 90/90 and reduced large errors from 38.12 to 17.24, luma MAE from 4.907 to 4.835 and chroma MAE from 6.288 to 6.163. The clip is a second picture source, with simulated radio conditions.

## Latency

Processing stays within the original piece of at most 2,016 samples at 15.36 MS/s (131.25 microseconds). A steering history of at least 40 pieces qualifies intervention while #49 keeps emitting. There is no extra piece, line or field queue and no access to the next piece. B still pays for detection and sometimes a second sum. All quality comparisons reported zero additional mean hold. A causal filter can change phase or sync without buffering.

A and B have separate meters around the combiner. The phase-to-row model starts downstream and excludes antenna CPU cost. Its B minus A timing includes host scheduling noise. The parallel quality CSVs are unsuitable for timing claims. The serial values below are one sample on a Ryzen 7 7800X3D with WSL Ubuntu and GCC 11.3. A always runs before B, which can affect caches. The CP and DSP instruction costs, queues, transport, scanout and optical latency remain unmeasured. Zero extra hold cannot establish zero glass-to-glass cost.

[Serial measurements](timing.csv) use seed 1337 and 14 scored NTSC intervals after 10 warmup fields. The table shows microseconds per piece for combination including the original CP sum. The last column is the separate modeled change in mean phase-to-row delay in microseconds. Each example matched 14/14.

| Trial and input | A mean | B mean | Added mean | A p99 | B p99 | Row change |
|---|---:|---:|---:|---:|---:|---:|
| Guarded, 20 MHz clean | 17.20 | 17.77 | +0.57 | 26.1 | 29.9 | -0.42 |
| Guarded, 20 MHz 600 Hz fades | 17.05 | 17.24 | +0.18 | 23.6 | 25.5 | -2.22 |
| Guarded, 20 MHz bursts | 17.68 | 19.53 | +1.85 | 36.8 | 48.4 | -1.72 |
| Guarded, 20 MHz weaker carrier and bursts | 17.74 | 19.84 | +2.10 | 26.7 | 43.9 | -2.30 |
| Guarded, 10 MHz bursts | 11.59 | 11.53 | -0.06 | 20.8 | 20.4 | -1.35 |
| FS-MRC, 10 MHz short echoes | 11.44 | 25.74 | +14.29 | 17.0 | 58.9 | -0.59 |

Only 61 of 1,792 blocks needed a new sum in each guarded 20 MHz burst example. The increase in p99 deserves more attention than the small average. Negative row changes are measurement variation and cannot offset the upstream cost. A device implementation would need a bounded fast path, a deadline check before committing extra work and the original sum ready to use.

## Reproduce on a PC

Use Linux or WSL from the checkout root with the submodule initialized. Use a new output folder for each run. In the browser choose a trial and **Run benchmark**. The four-input experiments use the native bench. The live preview has one input. [The channel profiles](../../simulator/lab/rf/PROFILES.md) describe the assumptions. [The case definitions](../../simulator/lab/antenna_bench.py) contain every impairment setting.

```sh
git -C mod rev-parse HEAD
python3 simulator/lab/antenna_bench.py --out out/repeat-matrix --jobs 8 \
  --fields 16 --warmup 10 --seeds 6749 40009 91387
python3 simulator/lab/antenna_bench.py --out out/repeat-extension --jobs 8 \
  --fields 36 --warmup 12 --trials mvdr adaptive --widths 20 \
  --cases burst near moving onset --seeds 101 202 303 404 505 606 707 808
python3 simulator/lab/antenna_bench.py --out out/repeat-holdout --jobs 8 \
  --fields 36 --warmup 12 --trials adaptive --standards NTSC --widths 20 \
  --cases burst near moving onset --seeds 3901 3902 3903 3904 3905 3906 3907 3908 3909 3910 3911 3912
python3 simulator/lab/antenna_bench.py --out out/repeat-serial --jobs 1 \
  --fields 14 --warmup 10 --standards NTSC --trials adaptive mvdr covmrc fsmrc \
  --cases clean fast600 burst near short --seeds 1337
python3 simulator/lab/antenna_report.py docs/antenna/matrix.csv --out out/comparison.html
python3 simulator/lab/antenna_report.py docs/antenna/holdout.csv --out out/holdout.html
```

Open the resulting HTML files locally. Filter by trial, case, standard, width or seed. The report weights each paired error by the number of shared valid intervals. The percentage reduction is one minus the ratio of B to A. A seed without a match contributes no paired error. Check both valid counts, the matched denominator and individual regressions. Each B has its own paired subset. The score is an observation on this mix of impairments, with no normalization to any flight distribution. See [scoring and timing](../../simulator/lab/README.md).

The runner checks A's field timing, lock and metrics across methods compiled in the same invocation. The archived matrices combine batches with matching scenario keys. The guarded trial was rerun after setting the mode policy. Host timing columns and row order vary. Reproduce the video and tests with

```sh
python3 simulator/lab/run.py --trial simulator/experiments/adaptive --video simulator/acadia.mp4 \
  --mhz 20 --preset clean --cnr 10 --array-profile spatial --interference .95 --strength 1 \
  --seed 1337 --fields 90 --preview 90 --out out/repeat-clip
python3 simulator/lab/check.py --trial simulator/lab/example --trial simulator/experiments/covmrc \
  --trial simulator/experiments/mvdr --trial simulator/experiments/fsmrc --trial simulator/experiments/adaptive
python3 simulator/lab/antenna_test.py
```

## What still needs evidence

All scored channels are synthetic. The fading model uses independent complex paths with maximum Doppler of 150 or 600 Hz. Interference has one seeded spatial direction and a dithered adjacent frequency. Real antenna coupling, airframe motion, simultaneous interferers and transmitter spectra can differ materially. One direction also favors the rank-one approximation. The measured gain targets interference. Clean reception, pure noise, collinear interference and unequal receiver noise showed no guarded improvement in the main sweep.

The next test is real compact IQP1 with uncombined IQ8X4. Use [the replay instructions](../../simulator/lab/README.md#compare-antennas-before-fm-decoding) and compare continuity, lock, picture detail and blind playback. Raw replay has no clean reference. Zero-strength parity was tested on generated packets with sequence wrap and a gap at both widths. A phase-only recording cannot recover the four inputs. Hardware trials should wait for evidence from independent recordings and a measured per-block execution budget.

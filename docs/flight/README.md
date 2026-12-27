# Simulated flight and receiver sensitivity

The [guarded receiver](../../simulator/experiments/fusion/) reduces impulse and adjacent-channel damage in stable NTSC tests. **The sensitivity threshold stayed the same as #49.** Its motion checks left the tested fast fades and flight routes unchanged. The most promising sensitivity result came from a separate tracker that occasionally lost lock. Keep it experimental.

## Explore the results

Start [Analog FPV Lab](../../README.md#quick-start). In **Benchmark settings** expand **Explore recorded benchmark results**. Pick **Held-out seeds**, `clicks`, NTSC, 20 MHz for a clear repair example. Pick **Weak NTSC**, 20 MHz and 1 dB to see both the tracker's gain and its loss on seed 8084. The grid shows changes by seed. Select a column to inspect picture quality, lock, outages and cost.

To run a new flight, select **Guarded reception**, choose a flight under **Benchmark settings**, click **Use flight settings**, then **Run benchmark**. Set adaptive mix to zero to check bypass. Use the native benchmark for four inputs. The live single-channel preview cannot evaluate an antenna algorithm.

## Results against #49

A runs the [pinned #49 receiver](../antenna/README.md) at `21d409b96debd3a47efc94b003e87c80b5102cd2`. B runs its own copy and can apply corrections within the current piece. Both get identical four-channel IQ. Only the scorer gets the independent clean reference. The sweep verifies the normalized source digest of the combining header and checks that trials agree on the reference field records for each common input.

### Interference and impulses

After the final steering guard was fixed, [four fresh seeds](../../simulator/lab/evidence/holdout.csv) supplied 80 scored intervals per row. All 80 matched. Large errors count pixels more than 64 luma codes from clean per matched interval. Y error is mean absolute luma error. A large percentage reduction can involve only a small part of the picture.

| NTSC control | Nominal CNR | Large errors A → B | Reduction | Y error A → B |
| --- | ---: | ---: | ---: | ---: |
| Adjacent bursts, 20 MHz | 10 dB | 131.5 → 8.5 | 93.5% | 5.759 → 5.700 |
| Adjacent bursts, 10 MHz | 10 dB | 1.1 → 1.1 | 0% | 5.289 → 5.289 |
| Impulses, 20 MHz | 16 dB | 2,573.8 → 1,057.5 | 58.9% | 5.189 → 4.774 |
| Impulses, 10 MHz | 16 dB | 3,093.4 → 2,960.0 | 4.3% | 4.507 → 4.464 |

These are targeted conditions. In the [broader sweep](../../simulator/lab/evidence/sweep.csv), pooling all ten CNR points by matched interval, the same three active cases reduced large errors by 2.4%, 10.2% and 0.4%, respectively. Detail can vary by seed even when large errors improve. PAL uses #49 throughout.

### Motion, lock and recovery

An initial short steering check allowed correction in two moving urban runs that then lost valid intervals. A second history now checks direction concentration over a longer period. During qualification the receiver emits #49 continuously. It does not wait for that history to fill before emitting samples.

- Across the sweep, [motion tests](../../simulator/lab/evidence/motion.csv), [continuous routes](../../simulator/lab/evidence/routes.csv) and held-out seeds, all 904 paired runs agreed on valid, usable and detail counts, longest unusable streak, half-line slip counts and return after loss.
- The four fast controls covered **2,880 scored intervals**. No correction activated and no displayed picture changed. The controls include rapid fading, a moving interferer and a transition out of clean acquisition.
- The flight profiles covered **8,064 scored intervals**, including 16 continuous runs of 144 intervals each. Guarded reception stayed on #49 throughout. There is no demonstrated improvement on these routes. The gap test removes 15,360 samples, and the blackout test drops three intervals starting at interval four. Recovery here concerns simulated signal loss only.

The [channel model](../../simulator/lab/rf/PROFILES.md) follows prescribed motion for an open pass, forest, urban reflections and racing. It derives path phase and delays from geometry, including bank, changing polarization, Doppler, correlated scatter, occlusion, reflections, two overlapping interferers, receiver mismatch and clipping. CNR is set before those effects. The trajectories and antenna patterns are synthetic. No measured range, receiver sensitivity in dBm or pilot visibility follows from this model.

### Sensitivity

A valid interval needs fresh lock, the right height, no input gap and alignment with clean within one line and the same field. A usable interval also needs Y error below 25. Detail needs Y error below 10, wire retention at least 75% and OSD agreement at least 90%. Missing and invalid intervals stay in the denominator. Picture errors use only matched intervals and are weighted by matched count. [Metric definitions](../../simulator/lab/README.md) explain the distinction.

The threshold is the lowest sampled CNR passing 90% there **and at every higher point**. Values outside the grid are censored. The [full table](thresholds.csv) includes usable and detail thresholds for all modes. Here are the usable thresholds in nominal dB for both #49 and guarded reception.

| Scene | NTSC 10 MHz | NTSC 20 MHz | PAL 10 MHz | PAL 20 MHz |
| --- | ---: | ---: | ---: | ---: |
| Steady | 2 | 2 | 26 | 6 |
| Open | 6 | 8 | 20 | 12 |
| Forest | 12 | 6 | >26 | 20 |
| Urban | 10 | 12 | >26 | >26 |
| Racing | 8 | 8 | 20 | 16 |

The [tracker sweep](../../simulator/lab/evidence/tracking.csv) used eight seeds on steady NTSC and a finer 0.5 dB grid. At 20 MHz the [usable crossing](tracking-thresholds.csv) moved from 1.5 to 1.0 dB. At 1 dB, 95 of 144 intervals were usable on A and 139 on B, but seed 8084 fell from 18 to 15 valid intervals. At 10 MHz the crossing stayed at 1 dB. The detail thresholds stayed at 3.5 and 4 dB respectively. The observed half-step gain is one grid interval. Adjacent fields share channel state, and eight seeds cannot establish reliability in flight.

### Other candidates

The [method comparison](../../simulator/lab/evidence/methods.csv) covers eight trials on the same 112 inputs each. Read lock counts alongside matched error. Each method is independently selectable. Earlier MRC, frequency-selective MRC and MVDR comparisons are [here](../antenna/README.md).

| Trial | Finding |
| --- | --- |
| [Noise-whitened tracker](../../simulator/experiments/track/) | The weak-signal result above did not generalize. Two of 112 runs lost valid intervals. |
| [Antenna subset](../../simulator/experiments/subset/) | One extra valid interval overall. No aggregate luma improvement. |
| [Sidelobe canceller](../../simulator/experiments/gsc/) | Two extra valid intervals overall. About 0.1% lower matched Y error. |
| [Adaptive channel filter](../../simulator/experiments/channel/) | Three runs lost valid intervals and the total detail count fell by 12. |
| [Wideband FIR](../../simulator/experiments/widefir/) | High-compute PC reference. On 56 matched NTSC short-echo intervals, 47.4% fewer large errors and 7.2% lower Y error. Long echoes increased Y and UV error by 3.9% and 5.9%. |
| [Subband MMSE](../../simulator/experiments/subband/) | A 32-bin fit with 16 causal taps cut short-echo NTSC large errors by 27.6%. Short-echo PAL lost nine valid intervals. |
| [FM repair](../../simulator/experiments/fmguard/) | Standalone correction cut large errors by 4.0% overall but lost one valid interval. Guarded reception restricts when it can intervene. |
| [RF-aware line cleanup](../../simulator/experiments/restore/) | Matched Y error fell 4.2%. Edge retention fell 0.26 percentage points. The filter is opt-in and charges its work to the display path. |

### Latency limits

No trial inserted a row hold in these comparisons. Guarded reception needs no future piece, line or field. [Serial host measurements](timing.csv) cover combining through phase correction. Across ten NTSC runs the extra mean was **0.10–6.43 µs per piece**, with a worst run p99 of 78.4 µs for B. A full 2,016-sample piece spans 131.25 µs at 15.36 MS/s. Short final pieces have less time. A separate Docker smoke test saw a 164.8 µs maximum on B. A low p99 does not guarantee a deadline.

The meter includes phase processing for both arms when `includes_phase=1`. Otherwise it covers combining alone. Row timings exclude this RF work. Picture trials record separate callback time. Use one worker to compare costs. Parallel sweeps and host scheduling distort timing. These tests cannot establish CEVA headroom or unchanged physical glass-to-glass latency. Real four-channel replays and device measurements remain necessary before deployment.

## Reproduce

Use a recursive checkout with Python 3.10+ and GCC or Clang on Linux or WSL. From the repository root, run any block below with a new output directory. `--keep-fields` adds the compressed field records. Each run also writes its plan and paired CSV. The default standards and widths cover NTSC and PAL at both 10 and 20 MHz. The nominal settings are in [sensitivity.py](../../simulator/lab/sensitivity.py) and [run.py](../../simulator/lab/run.py).

```sh
bench=simulator/lab/sensitivity.py
python3 "$bench" --out out/sweep --trials fusion --jobs 6 --keep-fields --require-parity \
  --scenes steady unequal burst clicks fast600 flight-open flight-forest flight-urban flight-race \
  --seeds 3179 8543 --cnr 0 2 4 6 8 10 12 16 20 26 --warmup 10 --fields 16
python3 simulator/lab/sensitivity_report.py out/sweep/pairs.csv --out out/sweep/report.html

python3 "$bench" --out out/motion --trials fusion --jobs 6 --nominal --require-parity \
  --scenes fast fast600 moving onset gap return --seeds 42 3589 4543 --warmup 10 --fields 20
python3 "$bench" --out out/routes --trials fusion --jobs 6 --nominal \
  --scenes flight-open flight-forest flight-urban flight-race --seeds 202612 --warmup 12 --fields 144
python3 "$bench" --out out/holdout --trials fusion --jobs 6 --nominal --require-parity \
  --scenes burst clicks fast600 onset flight-urban flight-race --seeds 7101 7102 7103 7104 --warmup 12 --fields 20

python3 "$bench" --out out/weak --trials track --jobs 6 --scenes steady --standards NTSC \
  --seeds 8081 8082 8083 8084 8085 8086 8087 8088 --cnr 0 .5 1 1.5 2 2.5 3 3.5 4 --warmup 12 --fields 18
python3 "$bench" --out out/trials --trials track subset gsc widefir channel fmguard restore subband \
  --scenes steady unequal burst echo long clicks fast fast600 moving onset flight-open flight-forest flight-urban flight-race \
  --seeds 1437 6607 --nominal --warmup 10 --fields 14 --jobs 6
python3 "$bench" --out out/timing --trials fusion --standards NTSC --jobs 1 --nominal --require-parity \
  --scenes steady fast600 burst clicks flight-urban --seeds 1337 --warmup 10 --fields 24
```

For a quick check of the stored results, regenerate a report without rerunning the receiver.

```sh
python3 simulator/lab/sensitivity_report.py simulator/lab/evidence/tracking.csv --out out/weak.html
python3 simulator/lab/sensitivity_test.py
```

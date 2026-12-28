# Dual-discriminator soft FM on the #49 receiver

**The fixed-point receiver kept the full recovery algorithm's 90% usability threshold in all four steady simulations.** The control processor still runs [the pinned #49 combiner](../../mod/hook/cp_mrc4.h). The [dual experiment](../../simulator/experiments/dual/README.md) uses its coherent sum, gain, SNR and weights. It drops the extra spatial solvers and raw-antenna phase passes. Signal processing stays inside the existing piece. All results here use simulated RF.

In Analog FPV Lab open **Benchmark settings → Explore recorded benchmark results → Dual FM and full recovery vs #49**. Choose between `dual` and `rescue` to see each receiver's paired scores and activity. The overlay includes 672 matching runs each for [dual](../../simulator/lab/evidence/dual.csv) and [full recovery](../../simulator/lab/evidence/rescue.csv).

## Steady signal

Each mode has 1,920 scored intervals over 12 CNRs and ten seeds. Triples are **#49 → full recovery → dual**. Gain is dual over #49.

| Mode | 90% usable CNR, dB | Gain | Missed intervals | Outage events | Event reduction | Detail passes |
|---|---:|---:|---:|---:|---:|---:|
| NTSC 10 MHz | +1 → −2 → −2 | 3 dB | 825 → 315 → 317 | 65 → 24 → 22 | 66.2% | 649 → 670 → 829 |
| NTSC 20 MHz | +2 → −2 → −2 | 4 dB | 844 → 323 → 323 | 73 → 23 → 23 | 68.5% | 637 → 758 → 833 |
| PAL 10 MHz | +2 → −2 → −2 | 4 dB | 930 → 309 → 315 | 91 → 27 → 24 | 73.6% | 507 → 797 → 1,037 |
| PAL 20 MHz | +3 → −2 → −2 | 5 dB | 948 → 322 → 322 | 84 → 22 → 22 | 73.8% | 347 → 806 → 859 |

Dual preserved every usable #49 interval here. Of 7,680 intervals, #49 delivered 4,327 valid pictures, full recovery 7,623 and dual 7,628. Compared with full recovery it produced eight more missed intervals in total and five fewer outage events. The extra detail passes did not translate into an earlier NTSC detail threshold. Eleven individual #49 detail passes were lost. The longest uninterrupted outage still reached the full 16-interval run at the weakest levels.

On the [three fresh seeds](validation/crossings.csv), both recovery methods sustained 90% usability from −2 dB in every steady mode. The gains over #49 were 5, 4, unresolved and 4 dB in table order. The PAL 10 MHz baseline passed and then failed at a higher CNR. These are sampled crossings on the selected grid. A 1 dB step around each crossing gives about ±1 dB of grid uncertainty on a difference. The intervals within a replay are correlated.

## Fading, interference and real pictures

- **Fast fading.** The fast, fast600, moving and clean-to-fast controls covered 4,032 intervals. Another 288 fast600 observations came from the timing sweep and 512 from the bundled clip. Across all 4,832, the lab detected no changed Y or UV pixels, no changed non-timing observations and no recovery activation. Bypass protects the original receiver's results, including its failures.
- **Weak-to-fast handoffs.** Across [1,280 initial](paired/summary.csv) and [1,200 longer](validation/summary.csv) intervals, usable counts went from 1,519 to 2,240. No individual usable or detail pass from #49 was lost. Recent weak acquisition can affect sync and spatial row cleanup after FM bypass. Pictures differ in these tests. Both groups informed development.
- **Mixed echo and burst interference.** The 0.60 echo and 0.95 interferer sweep reduced missed intervals from 1,285 to 649, compared with 706 for full recovery. Event counts went from 139 to 192, compared with 160 for full recovery. Two new misses relative to #49 occurred at 20 MHz. The sensitivity gains were 2, 1, 3 and unresolved dB. The [fresh mixed runs](validation/summary.csv) also showed more interruptions despite less missed time. This is still an open weakness.
- **Simulated flight.** Across 3,456 open, forest, race and urban intervals, valid pictures rose from 3,384 to 3,409. Misses fell from 75 to 49 and events from 51 to 26. No #49-usable interval was lost. Strict detail rose from 2,692 to 3,209, with one individual loss on PAL 10 MHz urban, seed 60433, interval 108. The nine other nominal scenarios, including a gap and reacquisition, gave 50 → 8 missed intervals in 1,440.
- **Natural pictures.** On the [Acadia clip](video.csv) through simulated RF, steady −1 dB gave 0 → 127 usable intervals out of 128, mixed 0 dB gave 38 → 108 out of 128. This checks content dependence. It supplies no evidence about actual over-the-air reception.

## Host timing and CEVA cost

A Ryzen 7 7800X3D under WSL with GCC 11.3 ran 36 single-worker replays per candidate, 121,392 RF pieces per receiver. The RF column includes combining through phase. Means weight each piece equally. The #49 column uses the upstream arm of the dual run. The full recovery run had its own upstream arm and matched its observations. The scene mix contains steady, mixed and fast600 at −1, +2 and +7 dB, seed 55343, 24 scored intervals after 12 warmup intervals.

| Mode | #49 mean µs | Full mean µs | Dual mean µs | Dual minus #49 µs | Highest dual run p99 µs | Highest dual piece µs |
|---|---:|---:|---:|---:|---:|---:|
| NTSC 10 MHz | 28.64 | 40.66 | 26.54 | −2.10 | 58.1 | 168.4 |
| NTSC 20 MHz | 34.23 | 45.10 | 32.52 | −1.71 | 60.5 | 144.2 |
| PAL 10 MHz | 28.57 | 40.91 | 26.48 | −2.09 | 63.9 | 172.1 |
| PAL 20 MHz | 34.21 | 44.91 | 32.64 | −1.57 | 63.2 | 372.0 |
| **All** | **31.41** | **42.90** | **29.54** | **−1.87** | **63.9** | **372.0** |

Steady −1 dB averaged **31.27 → 59.05 → 26.32 µs** in #49, full, dual order. The x86 vectorized primary filter helps here. Fast600 bypass averaged 0.34 µs more than #49. The largest per-run RF mean increase was 0.48 µs. The downstream mean row change across runs ranged from −40.72 to +0.50 µs. Lock and output histories affect those values. The model excludes RF work from the row number.

All measured row holds were zero. The filter has the original three-sample centre and requires no extra piece, line or field. A full 2,016-sample lab piece at 15.36 MS/s spans 131.25 µs. Eleven of 36 dual runs had at least one RF piece above that duration. The worst peak with FM enabled was 353.2 µs. The highest overall peak occurred in fast bypass. These timings cannot establish a hard deadline on a host or DSP.

The [five CEVA kernels](../../simulator/experiments/dual/ceva/README.md) sum to **12,662 NTSC / 12,660 PAL instruction packets per 1,920 samples**, about half the sum with full per-lane normalization. The chained tests matched the integer model on 15,360 outputs. A shared 296-byte packed initializer expands to 2,688 / 2,944 bytes. A deployment still needs tile layout, history repair, expansion, partial blends and offset-corrected output integrated into the worker. No hardware timing, power, range or glass-to-glass measurement was made.

## Scoring and reproduction

Use the [registered clean pulse clock](../rescue/README.md) for both arms. The reference correction fixes the clean PAL timing bias and never feeds a receiver. The normal UI run uses the original clean decoder. A usable interval is valid with luma mean absolute error below 25. Detail additionally requires luma error below 10, wire retention ≥75% and OSD retention ≥90%. Every missing picture counts. An event is a contiguous group of misses within one replay. A recovery can divide a long event into shorter ones.

[Thresholds](paired/crossings.csv) · [Steady CNR points](pooled/points.csv) · [Scene totals](paired/summary.csv) · [Individual losses](paired/regressions.csv) · [Additional losses](validation/regressions.csv) · [Serial timings](paired/timing.csv)

From the repository root on Linux or WSL, use a C compiler and Python 3.10+. The video check also needs FFmpeg. Choose a fresh output directory for each run.

```sh
JOBS=6 sh docs/dual/replay.sh out/replay-dual
python3 -B simulator/experiments/rescue/video.py --trial simulator/experiments/dual --jobs 3 --out out/replay-dual/video.csv
```

[replay.sh](replay.sh) runs both candidates and checks matching #49 observation digests. Published comparisons reuse the original full-recovery archives where available. The additional grids and serial timings ran both candidates together. The tests check the pinned revision `21d409b96debd3a47efc94b003e87c80b5102cd2`, settings, reference, field pairing, aggregated scores and zero hold. The tables keep the longer handoffs and fresh grids separate. Host times vary by machine and load. Only use the single-worker timing rows for cost comparisons.

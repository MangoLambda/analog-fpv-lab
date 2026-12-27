# Unified adaptive receiver

Select **Unified adaptive receiver** in Analog FPV Lab and run a native benchmark. Start with a clean moving chart, NTSC, 20 MHz, the `spatial` array profile, 20 dB CNR, 60% echo, 95% interference and seed 1337. Set correction strength to 100%. The report shows how often all four methods contributed to the same filter. At zero strength B is a second upstream receiver.

## One filter for four antennas

The CP runs #49 on the current IQ piece before the experiment. Its integer weights, gain control and already-combined bytes are preserved on any rejection. The experiment gets the original four inputs, bandwidth, standard, piece size and CP state. It has no clean reference, flight parameters, seed, channel model or lock scores.

1. **MRC** supplies a unit vector b in the #49 phase frame. The adaptive filter starts at b. The CP keeps updating even when a correction is accepted.
2. **Frequency-selective MRC** splits the four-channel vector into overlapping complementary branches x[n] ± x[n−2]. Correlation with the corresponding MRC signals estimates a spatial response for each band. Normalize both matched vectors to unit response along b. Their half-sum is the direct coefficient and their half-difference the delayed coefficient. Subtract b from the direct term to obtain a correction. This is a two-band approximation with no analysis window to fill.
3. **Loaded MVDR** estimates the wanted direction d from the channel centre and the interfering covariance from channel edges. It solves (R_edge + λI)w = d using Cholesky factorization and scales the direction into the same phase and gain convention as #49. An interferer aligned with the desired signal cannot safely be nulled.
4. **MMSE** fits a different target. For z = bᴴx, let r = Σ|z|² / Σ|z|. The blind residual is e = r z / max(1, |z|) − z. The regularized Wiener solution to (R_xx + λI)w = Σx e* predicts this residual from the four raw arms. It uses full-channel covariance and the FM envelope. It assumes no known transmitted symbols.

The experiment collects these statistics together at one position per 32 samples. A second set of positions, offset by 16, tests the proposed correction for reduced normalized envelope variance and bounded gain. Selection and strength depend on edge energy, spatial separation, sustained envelope correlation and signal stability. One fixed-point pass applies the combined direct and delayed vectors. The optional SSE2 path and scalar implementation share the same scale and rounding. Exactly two prior raw sample vectors cross a piece boundary.

## Admission and fallback

Short and long histories of the #49 spatial direction ignore common phase rotation. A current-direction check catches abrupt fade onset before these histories can adapt. Fast motion or a signal-level transition returns #49. Coherent short echoes can activate FS-MRC and MMSE together on NTSC. All four methods can participate on a spatial burst in any supported mode. PAL requires a qualifying burst, and at 10 MHz also requires 2,048 pieces of receiver history to protect acquisition. The receiver continues emitting #49 during qualification. A gap clears the adapter.

The [FM impulse guard](../fmguard/) can repair increments on steady NTSC pieces without a spatial correction. Retaining a constant rotation preserves the next increment when the guard disengages. Downstream video decoding and row scheduling stay upstream. RF-aware image smoothing remains a separate experiment.

This has the same input and release granularity as #49. The current piece supplies the statistics, including held-out positions, before its output is computed. It needs no additional future piece, row or field. The frozen filter is causal at sample level. The estimator operates at piece level. RF timings include both arms through phase correction and exclude row processing. Physical glass-to-glass delay remains unmeasured.

## How to check it

```sh
python3 simulator/lab/run.py --trial simulator/experiments/unified --strength 1 --preset clean \
  --array-profile spatial --cnr 20 --echo .60 --interference .95 --seed 1337 \
  --mhz 20 --warmup 10 --fields 16 --preview 16
python3 simulator/lab/check.py --trial simulator/experiments/unified
```

The optional `trial.csv` counts only scored pieces. `estimated` counts full fits, including rejected proposals. The FS-MRC, MVDR and MMSE counters record coefficients that differ after rounding if the corresponding term is removed with the other terms fixed. `joint` requires all three on one MRC output. A weight change need not change a displayed pixel. `veto` includes steering qualification and motion rejection. The separate active count also includes phase repairs.

[Benchmark results and replay commands](../../../docs/unified/README.md) include a second test of contribution. [ablate.py](ablate.py) disables each correction in turn before validation and replays the receiver, allowing its accept/reject decisions to change. All fits and their confidence checks stay available. This isolates the value of a correction and cannot establish the cost of removing an estimator.

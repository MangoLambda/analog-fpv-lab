# Dual FM for CEVA

Select **Dual FM for CEVA** in Analog FPV Lab and run a native benchmark. Try the bundled clip, standard array, NTSC 10 MHz, clean preset, −1 dB CNR, seed 92357, 24 intervals, strength 100%. Set strength to zero for a bypass check. The live single-input player cannot model four antennas.

[Paired results and reproduction commands](../../../docs/dual/README.md) · [Offline vector tests](ceva/README.md) · [Full recovery experiment](../rescue/README.md)

## Signal path

1. Keep the original #49 four-antenna MRC weights, estimator, gain control and coherent sum. The candidate reads the weights and SNR once per piece. It never adjusts the sum or reads raw antenna samples. This saves the four separate differential-phase passes and the adaptive spatial corrections in full recovery.
2. [Gate](gate.h) on short and long spatial stability, smoothed SNR and alignment with the recent array direction. A sharp change vetoes weak recovery for up to 32 pieces. A moderate reflected channel can requalify after three consistent observations. These are state updates. The current data continues to flow during qualification.
3. In weak mode, run the primary [seven-tap FIR](filter.h) with Q14 taps at #49's three-sample centre and use its phase table. Preserve carrier-offset estimation before any FM correction. Form a second estimate from the complex product of two adjacent pair sums, two samples apart. [Six CORDIC turns](ceva/lag.h) following a 45-degree rotation produce a phase byte. The first five outputs use full normalization because gain can change at the piece boundary. Subsequent samples use the known gain and a fixed shift.
4. [Detect sync tips](tone.h) using a Q13 oscillator, four-sample groups and six successive groups per confidence estimate. Compute each group once, subtract expired sums, then compare against scaled power to get one of 17 weights. End windows are clamped inside the current piece. The tone constants are empirical and need verification across camera deviations and tuning offsets.
5. [Combine the two FM increments](blend.h) after carrier-offset correction. At full strength a single variable multiply suffices per sample. The PC decoder expects phase, so integrate the correction modulo 256. Retain that rotation across bypass to avoid a false FM step. A stream of corrected increments can skip phase reconstruction.
6. Reuse the [vertical pulse check](../rescue/sync.h) and [spatial luma cleanup](../rescue/detail.h). After leaving recovery, cleanup alone may stay active for up to 2,048 pieces while weak-signal level estimates settle. This does not hold output. The direct fast-fading tests also require these stages to remain inactive. A handoff after weak acquisition has a different history and is scored separately.

All per-sample FM operations are integer. Oscillator initialization and control are floating point on the PC. The C implementation has scalar, SSE2 and runtime AVX2 paths. The receiver cannot see the clean reference, CNR setting, scene, seed or a future piece. Registration affects scoring only. A partial piece shorter than 128 samples uses the upstream filter.

## Verification

```sh
docker compose -f simulator/compose.yaml run --rm --build -T lab python3 simulator/lab/check.py --trial simulator/experiments/dual
python3 -B simulator/experiments/dual/compare_test.py
python3 -B simulator/lab/sensitivity_test.py
```

[dual_test.c](dual_test.c) checks all blend strengths, clamped windows, tails, filter parity, motion veto, phase continuity and reset. [lag_test.c](ceva/lag_test.c) checks native batches against the scalar model. Define `DUAL_SCALAR` or `DUAL_NO_AVX2` to exercise fallbacks. [checks.py](checks.py) covers clean input, weak recovery, fast fading, bypass and a sample gap at both bandwidths.

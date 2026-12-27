# Four-antenna channel profiles

Use `--array-profile` with the native synthetic [RF bench](README.md).
The runner passes the name to `rf_reset` through `LAB_ARRAY_PROFILE`.
Omitting it selects `standard`. A profile changes the impaired I/Q **before**
both receivers see it. The clean reference keeps its own samples and receiver
state. No steering vector, Doppler rate, burst flag or clean sample is supplied
to the combiner.

## First comparison

From the repository root on Linux or WSL, run the same channel with a
frequency-selective combiner and with its correction disabled.

```sh
for strength in 0 1
do
  python3 simulator/lab/run.py --trial simulator/experiments/fsmrc \
    --method antenna --strength "$strength" --seed 1337 --mhz 20 \
    --preset clean --cnr 12 --array-profile echoes --echo 0.55 \
    --warmup 12 --fields 60
done
```

For each row below start with `--preset clean --cnr 12`. This leaves clock
error, impulse count and any unlisted impairment at zero. Seed 1337 is useful
for development. Reserve other seeds before tuning and report all of their
results, including lost lock. Repeat at 10 and 20 MHz, with NTSC and
`--pal`. Try `--gap 4 15360` separately for a 1 ms interruption. Use
`--preset clean` alone to check the zero-impairment case for each profile.

| Profile | Additional flags | What to compare |
| --- | --- | --- |
| `standard` | none | Original channel at the same nominal CNR |
| `unequal` | none | Bias from treating a single noisy arm as a coherent interferer |
| `fast` | `--fade 1` | Tracking through independent 150 Hz fades |
| `fast600` | `--fade 1` | The same paths moving four times as fast |
| `spatial` | `--interference 0.7` | Rejection of a coherent burst from a seeded direction |
| `spatial-fast` | `--interference 0.7 --fade 1` | The same burst while the wanted signal fades at 150 Hz |
| `echoes` | `--echo 0.55` | Delayed energy with different strengths and delays on each antenna |
| `collinear` | `--interference 0.7` | Negative control for spatial rejection |

## Model details

* **Unequal noise.** The four complex noise powers are multiplied by
  2.4, 0.2, 1.0 and 0.4 in antenna order. Mean input noise power is unchanged.
  Each arm still has independent noise and the usual gain and ADC limits.
* **Complex fading.** Each arm has 16 equal-power tones. Arrival angles are
  independently jittered in 16 equal intervals over a half-circle. Each tone
  has a random initial phase and Doppler frequency `f_max × cos(angle)`.
  The maximum is 150 or 600 Hz. The normalized sum `g` has unit ensemble
  power. For fade setting `f`, the direct path multiplier is
  `sqrt(1 − f²) + f × g`, replacing the standard slow dip. Try 0.7 for a
  partial line-of-sight component. Deep fades remain in the signal.
  A separate seeded generator leaves noise, bursts and impulse timing alone.
  Phase is evaluated from elapsed sample time at 15.36 MS/s every 64 samples
  and at block boundaries. Pair sampling at 20 MHz preserves the same motion.
* **Spatial interference.** All antennas receive one copy of the bench's
  bursty, frequency-dithered adjacent signal near +5.8 MHz. Each copy has
  half the event voltage and the same phase increment between consecutive
  antennas. A separate seed permutation selects that increment uniformly on
  a 4,096-point circle. It stays fixed throughout a run and can happen to
  align closely with the wanted signal. The two spatial profiles use the
  same direction for the same seed. If impulses are enabled, they use the
  same steering and replace the incident sample as in the standard model.
* **Collinear control.** The event follows the instantaneous direct vector
  normalized to the same total incident power as the spatial profile.
  With echo off, a spatial null here also removes the wanted carrier.
  Filtering in frequency and time can still help. Compare with `spatial`
  at the same seed, CNR, interference and zero fade.
* **Echoes.** Each arm retains the bench's rotating reflection phase.
  Delays are 1.375, 4.125, 8.375 and 13.875 samples at 15.36 MS/s, about
  90, 269, 545 and 903 ns. The bench interpolates at the raw sample rate.
  Reflected voltages are 0.35, 0.80, 0.65 and 1.00 times the echo setting
  and each arm's nominal direct voltage.

These are controlled stress cases with assumed channel statistics. The
finite tone sum approximates diffuse fading. The phase progression is a
synthetic array geometry. Neither has been calibrated against N3 antennas.
Compare valid intervals and picture error alongside native combining cost
and B−A row latency. Host timings cannot establish CEVA utilization,
on-goggles latency or flight range.

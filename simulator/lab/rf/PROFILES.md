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

## Continuous flight scenarios

Choose a flight profile and supply the four controls together. Start with
`--preset clean` to leave impulse count and camera drift at zero.

| Profile | CNR (dB) | Echo | Fade | Interference | Forward / lateral / height excursion (m) | Turn / body frequency (Hz) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `flight-open` | 16 | 0.30 | 0.25 | 0.10 | 72 ± 26 / ±39 / 17 ± 7 | 0.075 / 0.63 |
| `flight-forest` | 12 | 0.45 | 0.75 | 0.15 | 37 ± 12 / ±15 / 5 ± 1.8 | 0.130 / 1.50 |
| `flight-urban` | 13 | 0.70 | 0.55 | 0.70 | 54 ± 19 / ±24 / 13 ± 6 | 0.110 / 1.10 |
| `flight-race` | 14 | 0.50 | 0.55 | 0.40 | 25 ± 12 / ±14 / 3 ± 1.6 | 0.260 / 3.10 |

```sh
python3 simulator/lab/run.py --trial simulator/experiments/covmrc \
  --method antenna --array-profile flight-race --preset clean \
  --cnr 14 --echo 0.50 --fade 0.55 --interference 0.40 \
  --mhz 20 --seed 1337 --warmup 12 --fields 60
```

Short comparisons sample part of a trajectory. For the slowest route,
1,200 NTSC or 1,000 PAL fields cover about 20 seconds. Use several seeds
to vary initial position and attitude. Keep the seed, field count, warmup,
standard and bandwidth fixed when comparing algorithms. Forward and lateral
coordinates give distances relative to the pilot,
with height measured above the ground. Geometry and attitude advance in
sample time, including during camera restarts and simulated sample loss.

### Propagation assumptions

* Each coordinate follows a sinusoid with a seeded phase. Lateral and
  vertical rates are 0.81 and 1.34 times the turn rate. Roll combines the
  body rate with a faster component at 2.31 times that rate. Bank amplitude
  ranges from 0.42 rad in open flight to 1.27 rad in racing. Pitch, yaw and
  head motion change the projected polarization and direction of arrival.
  The receiver is a 98 by 52 mm rectangular array at 1.65 m height, with
  alternating slant polarizations and 0.37 cross-polar voltage response.
* Path length determines carrier phase at an assumed 5.806 GHz. Doppler
  follows the motion of the path. A common residual frequency error ranges
  from −1.2 to +1.2 kHz. Direct voltage scales as nominal forward distance
  divided by slant range. CNR is a drive setting before geometry, shading,
  polarization and analog filtering. Actual received CNR varies with time.
* Six nearby scatterers at 3 m radius contribute unresolved copies of
  the same signal. The antennas see different projections of these shared
  paths. Fade controls their voltage and the depth of periodic occlusions.
  The forest scenario has the deepest occlusion. The ground image has
  inverted polarity. A vertical reflecting wall and a remote scatterer
  add two longer paths. All three delays use excess path length divided by
  light speed, with fractional complex interpolation. Echo scales their
  voltages. In route order, the ground / wall / remote factors are
  0.94 / 0.22 / 0.12, 0.55 / 0.55 / 0.41, 0.43 / 0.84 / 0.56 and
  0.75 / 0.65 / 0.32. The model interpolates wanted path coefficients
  and delays between points 64 samples apart at 15.36 MS/s.
* Two independent burst generators share the interference setting. The
  existing adjacent FM source near +5.8 MHz is joined by another near
  −4.35 MHz for about 0.51 ms every 7.67 ms. Each signal has one seeded
  direction and polarization shared by the four arms. Bursts may overlap.
  Impulses still replace a sample. Small per-arm gain and quadrature errors,
  independent noise, drifting DC leakage, the existing gain controller and
  signed 8-bit saturation apply before the receivers consume the samples.

The full clean setting bypasses the moving channel. `--acquire-clean`
therefore switches from the clean signal to the current position at the
start of scoring. Setting CNR below 60 dB alone enables motion and the
front-end errors. Set echo, fade or interference to zero to disable its
respective paths. Use `standard` to isolate noise without motion.

These are reproducible synthetic trajectories. Orientation is prescribed,
with simplified polarization, reflection strength and visibility. There is
no aerodynamic solver, terrain survey or measured antenna pattern. All
absolute propagation delays are referenced to the direct path. The model
does not predict physical propagation latency or a maximum flight distance.

### Focused verification

Run from the repository root on Linux or WSL. The first command builds an
independent check for continuous geometry, delay limits, burst superposition,
ADC bounds, replay, reset and reference isolation across both standards and
widths. The Python test also checks the zero-strength antenna path.

```sh
cc -O3 -std=c11 -ffp-contract=off -DCVBS_OUT_YUV -DIQP_NO_STDINT \
  simulator/lab/rf/flight_test.c simulator/channel.c mod/view/iqlp.c \
  -lm -o /tmp/rf_flight_test
/tmp/rf_flight_test
python3 -B simulator/lab/antenna_test.py
```

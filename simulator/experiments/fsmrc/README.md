# Frequency-selective MRC

This PC experiment keeps the upstream noise-weighted four-antenna sum as
the direct path. Eight delayed complex taps per antenna add a frequency-dependent
correction before phase extraction. The taps minimize normalized FM envelope
variance. Training uses every fourth sample and affects later blocks only.
The FIR uses the previous eight samples and adds no look-ahead or packet hold.

Correction requires correlated envelope fluctuations above the estimated noise,
stable steering and two successive improvements on new data. A burst, a short
block or loss of steering coherence clears the state. Zero strength leaves the
upstream bytes untouched. The native implementation uses GCC or Clang vectors.

From the repository root on Linux or WSL, run

```sh
python3 simulator/lab/run.py --trial simulator/experiments/fsmrc --strength 1 \
  --preset clean --cnr 20 --echo .6 --seed 1337 --fields 10 --mhz 20
python3 simulator/lab/check.py --trial simulator/experiments/fsmrc
```

The [shared stability check](../covmrc/stability.h) also needs 40 blocks of
steering history. Short alignment alone missed fast fades in the presence
of a strong reflection. The confidence filter rejects sporadic evidence
before training. These guards delay activation while #49 keeps emitting.

See [paired results](../../../docs/antenna/README.md). Better envelope
statistics can coincide with worse luma or lost fields. This trial remains
separate from the recommended guarded spatial receiver.

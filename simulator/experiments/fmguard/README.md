# FM impulse repair

This native trial keeps the upstream four-antenna sum. It repairs the short run of invalid FM increments that a high-power transient can leave across several pixels. The clean path and A never call the repair.

The inexpensive probe samples one envelope in four and verifies a surge against the preceding three. A surge starts full-rate observation on the next piece. Three distinct high-power runs with large frequency departures must recur within a short interval to arm correction. The threshold tracks envelope power and its absolute deviation. This protects normal edges, gradual fades and gain changes.

Once armed, the filter uses the current and earlier IQ pairs and the current and earlier phase samples. The seven-tap channel filter already delays the phase by three samples. Two high powers can flag a burst as it arrives at the discriminator. A short average of previous reliable frequency increments predicts local composite video for up to 24 samples. Strength blends increments toward that prediction. Returning to a raw absolute phase would create another click, so the receiver carries a constant modulo-256 rotation forward. The offset estimator sees only unmodified phase.

There is no extra sample, line or field hold. The host front-end meter includes the callback. Active blocks count changes to FM increments. The row model excludes this cost. Neither number measures on-device or glass-to-glass latency.

## Reproduce

Run from the Analog Lab root on Linux or WSL.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/fmguard --preset clean --hits 1200 --strength 1 --seed 1337 --fields 6 --warmup 8 --mhz 20
python3 simulator/lab/check.py --trial simulator/experiments/fmguard
```

Repeat the first command with `--strength 0` and then with `--mhz 10 --cnr 16`. Compare matched intervals, large errors, brightness, colour and edge retention together. See [checks.py](checks.py) for fast fading and PAL gap controls.

This is selective concealment. It can miss scattered clicks and low-power noise. A real edge inside an overpowered interval can be flattened. Compare lock counts as well as scores, particularly on PAL during heavy interference. Results depend on the synthetic impulse and channel models.

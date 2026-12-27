# RF-aware line cleanup

This native trial keeps the original four-antenna combiner and FM decoder. It operates on B’s newly copied display lines before the receiver’s temporal filter and scaler. It never writes decoder state or previously released rows.

The current phase packet provides a coarse estimate of how often consecutive FM increments disagree sharply. Packets and scanlines have different boundaries. The packet decides whether to attempt cleanup, while the measured sync-tip noise and click mask localize the work to the decoded line. Short packets, low noise and lost lines bypass the filter.

The filter uses a small horizontal average only when both sides and the local curvature are consistent with a flat patch. Strong noise bypasses chroma smoothing to leave the receiver's existing colour suppression in control. For an isolated luma outlier, the decoder must have marked a click. Both shoulders and the preceding line must agree on the underlying brightness. The preceding line only vetoes changes. A scratch line prevents earlier pixel writes from affecting later pixels in the same pass.

No future line, field, or phase packet is required. The row model includes this callback in B’s `trial_us` and `trial_calls`. In `antenna.csv`, active blocks stay at zero because no RF sum is replaced. Host times cannot establish glass-to-glass delay on the goggles.

## Reproduce

From the Analog Lab root on Linux or WSL run

```sh
python3 simulator/lab/run.py --trial simulator/experiments/restore --preset weak --strength 1 --seed 1337 --mhz 20 --fields 6 --warmup 8
python3 simulator/lab/check.py --trial simulator/experiments/restore
```

Repeat with `--mhz 10`, `--pal`, and `--strength 0`. Inspect matched intervals, brightness and colour error, edge retention and the wire and OSD scores. Smoothing can soften faint texture, especially during breakup. It cannot recover synchronization or missing lines. [The checks](checks.py) limit detail loss on the weak moving chart and exercise a clean PAL gap and bypass.

# Noise-whitened tracking MRC

This PC trial estimates a rank-one channel from all six complex antenna
cross-correlations. Diagonal power left over after fitting the channel
estimates each receiver's noise. A fast covariance estimate detects motion
against the long-term direction. A scalar uncertainty update controls the
tracking gain. The resulting inverse-noise weights stay in the phase frame
of upstream #49. Unstable steering, bursts and insufficient history keep
the upstream bytes. The receiver uses the current piece and its past only.

Run from the lab root with Linux or WSL.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/track --preset clean \
  --array-profile unequal --cnr 5 --mhz 20 --strength 1 --seed 1337 --fields 8 --warmup 8
python3 simulator/lab/check.py --trial simulator/experiments/track
```

In the synthetic unequal-noise NTSC case, 8/8 intervals matched at each
width. Luma MAE fell from 5.914 to 5.899 at 10 MHz and 6.251 to 6.215 at
20 MHz. Added combination time on one WSL host was about 5 and 7 µs per
piece respectively. Modeled mean row latency changed by −2.25 and +2.47 µs
respectively, with zero extra buffering. The row model excludes combiner
time. This gives no on-device latency estimate.

Gains were small and inconsistent. In the 20 MHz weak case with echo 0.12
and fade 0.12, mean large errors increased from 1,898 to 2,084. In PAL
at 10 MHz with unequal noise and seed 517, valid intervals fell from 7/10
to 6/10. This trial needs further evaluation before any live use.

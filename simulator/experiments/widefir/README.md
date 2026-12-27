# Wideband FIR equalizer

This PC reference keeps the upstream #49 direct path and adds 16 delayed
complex taps per antenna. The coefficients minimize variation in FM
envelope power. Every sixteenth sample contributes to a regularized
Gauss–Newton fit. Four conjugate-gradient iterations approximate the step
without forming or inverting a 128 × 128 matrix. The native implementation
uses GCC or Clang vectors.

The FIR reads only past samples. Each piece tests the previous fit before
training the next one. Activating correction requires stable steering,
correlated envelope fluctuations and two successive improvements on new
data. A gain limit bounds delayed noise amplification. More ridge loading
pulls the correction toward zero, which can protect noisy detail but can
also leave more residual echo. Lower envelope variation alone does not
guarantee accurate FM phase or color.

Run from the lab root on Linux or WSL.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/widefir --preset clean \
  --cnr 20 --echo .6 --mhz 10 --seed 1337 --fields 8 --warmup 8 --strength 1
python3 simulator/lab/check.py --trial simulator/experiments/widefir
```

In this short synthetic NTSC check, 8/8 intervals matched at each bandwidth.
Mean large errors fell from 1,750 to 622 at 10 MHz and 1,986 to 1,217 at
20 MHz. Added combining time on one WSL host averaged 47 and 49 µs per
block respectively. Mean modeled row latency changed by +0.10 and −3.38 µs
with zero extra buffering. The row model excludes combining cost and
cannot predict on-device latency.

In the longer-delay `echoes` profile at 16 dB CNR, echo 0.75 and fade
0.15, chroma MAE increased from 5.34 to 5.66 and 5.70 to 6.04. The short
echo case with PAL and seed 517 lost one valid interval at 10 MHz. These
development checks support further testing before any live use.

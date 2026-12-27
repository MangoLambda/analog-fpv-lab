# Causal subband MMSE

This native PC reference fits a correction to the #49 combiner. Every
256 samples it observes a window of 32 complex samples on each antenna.
The blind target moves the combined FM signal toward a constant envelope
while retaining its phase. A loaded four-channel Wiener solve in each bin
predicts that correction. The fit uses the received signal alone.

An inverse transform retains only taps 0 through 15. Each piece uses the
previous fit, rotated into the current #49 phase frame. The convolution reads
the present and past IQ only. Two successive reductions in normalized
envelope variance qualify correction. Unstable steering, low confidence or
a sample gap returns the receiver to the original combiner.

From the lab root on Linux or WSL, run

```sh
python3 simulator/lab/run.py --trial simulator/experiments/subband --preset clean \
  --mhz 10 --cnr 20 --echo .6 --seed 1337 --strength 1 --warmup 8 --fields 8
python3 simulator/lab/check.py --trial simulator/experiments/subband
```

In this short synthetic NTSC check, 8/8 intervals matched at both widths.
At 10 and 20 MHz respectively, mean chroma error changed from 6.77 to 6.13
and 6.66 to 6.34. Clean and fast-fading controls bypassed correction.
Results depended on the input. With PAL and seed 517, chroma error rose
from 8.47 to 10.84 at 10 MHz and from 8.56 to 9.17 at 20 MHz.

Added buffering was zero. Modeled mean row latency changed by +4.44 and
−1.06 µs respectively in the NTSC check. The row model excludes combining,
which added about 109 and 105 µs per block on a busy WSL host. Host load
varied during this run. These timings cannot establish real-time capacity
or predict latency on goggles.

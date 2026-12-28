# Six-group sync confidence

Run the [offline check](window.py) from the lab root on Linux or WSL after the [parent setup](../README.md).

```sh
python3 -B simulator/experiments/dual/ceva/window/window.py
```

This benchmark starts with three chronological planes of 32-bit group sums for the real, imaginary and power terms from [tone_four](../../tone.h). Six successive groups form one 24-sample window. Each iteration evaluates 16 overlapping windows in parallel. The first five loads on each plane advance four bytes each, and the sixth advances 44 bytes, for a net advance of 16 group sums. This trades more reads for independent lanes.

The detector rounds the two signed sums and packs them as one complex pair per lane. Two complex self-products recover the squared magnitude. The first retains the bits from position 14 up, and the second supplies bits 7 through 13. Adding one and shifting right one rounds exactly as in the C implementation. For the IQ8 input range the upper part fits in 16 bits. Power and threshold calculations use 32-bit lanes.

For each window, `v = 400*mag - 57*p`. The kernel starts at `v - 16*p` and tests steps 16, 8, 4 and 2. A failed trial restores its subtraction. Each negative sign mask contributes the corresponding negative bit weight. Adding 15 gives the lower four bits of the clipped result. A separate test of `v >= 32*p` gives the final saturation step. A zero-power mask and multiplication by eight produce weights from 0 to 128.

| Setup packets | Packets per 16 windows | Total per 480 windows | Instruction bytes | Constants |
| ---: | ---: | ---: | ---: | ---: |
| 33 | 112 | 3,393 | 632 | 448 bytes |

The strict simulator matched the compiled [C detector](../../tone.h) for 11,520 NTSC and 11,520 PAL windows. Each standard exercised all 17 confidence levels. Tests cover seeded noise and varying tone strength at all four IQ8 gain shifts, negative rails, a clipped sync tone, zero and tiny signals.

## Measurement boundary

The 480-window test uses 485 complete group sums from 1,940 synthetic samples. This fixed workload matches the output count of a 1,920-sample piece. The lab uses existing history and clamps the last windows inside the acquired piece to avoid waiting for more input. A worker integration must preserve those boundaries.

Instruction counts include group loads, accumulation, rounding, comparisons, zero-power handling and 32-bit output stores. They exclude forming the groups, converting [the tone kernel's tile order](../tone/README.md) into chronological planes, handling piece boundaries and expanding weights for [the FM blend](../blend/README.md). The scratch addresses are local to this simulation. The code size excludes halt and padding. Hardware scheduling, data movement and elapsed time remain unmeasured.

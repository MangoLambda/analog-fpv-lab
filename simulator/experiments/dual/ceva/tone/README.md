# Four-sample sync detector kernel

Run the optional [simulator](tone.py) from the lab root on Linux or WSL with Python 3.10+ and a C11 compiler. Follow the [parent setup](../README.md) for the pinned OpenOFDM checkout. The test assembles in memory and compiles a temporary scalar oracle from [tone.h](../../tone.h).

```sh
python3 -B simulator/experiments/dual/ceva/tone/tone.py
```

Each simulated 1,920-sample batch produces 480 complex four-sample correlations and 480 exact power sums. The four fixtures cover random IQ8, both components at -128, near-zero values and a negative sync tone. Each runs at all four gain shifts and in both video standards. All 15,360 groups matched the C function `tone_four` exactly with strict simulator hazard checking enabled.

| Standard | Q13 oscillator | Table bytes | Setup packets | Loop packets | Total packets |
| --- | --- | ---: | ---: | ---: | ---: |
| NTSC | 49 cycles in 256 samples | 1,024 | 26 | 1,064 | 1,090 |
| PAL | 63 cycles in 320 samples | 1,280 | 26 | 1,062 | 1,088 |

The loop loads a 64-sample tile and coefficients, transposes the four offsets into 16 parallel groups, rotates each sample, computes power, adds four terms, stores both outputs and wraps the coefficient pointer. NTSC needs one more pointer reset than PAL. The program occupies 342 instruction bytes before the final simulator halt and alignment.

The input pairs are packed signed halfwords at `IQ8 * 2^(7-up)` for a constant `up` from 0 to 3. Each complex multiply shifts the combined result right by 15, matching the Q13 rotation of the C path after its four-bit input shift. For power, multiplying the input byte pair scaled by 128 by its conjugate scaled by 256 gives the exact squared norm after that shift. At (-128, -128) the result is 0x00008000. A 32-bit add preserves that positive value. The final left shift by `6 - 2*up` restores the C power scale.

## Measurement boundary

The benchmark uses one coefficient period and 7,680 bytes of packed input. The 3,840 bytes of outputs are in tile order. Group indices within a tile are 0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15. The test uses that mapping to compare with C. A receiver needs to account for this layout when reducing six consecutive groups into the 24-sample window.

The count covers the group primitive only. It excludes input packing, coefficient preparation, gain selection, mixed-gain boundary repair, extra history and tail groups, output reordering, six-group accumulation, confidence calculation and FM blending. A piece can begin with history at a different gain. That boundary needs separate treatment before this constant-gain primitive can be used. The scratch layout is for an isolated simulation. Integration memory, instruction scheduling on silicon, hardware deadlines and physical latency remain unmeasured.

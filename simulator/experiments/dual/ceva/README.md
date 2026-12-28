# Offline CEVA-XC microbenchmarks

Run from the lab root on Linux or WSL with a C11 compiler, Python 3.10+ and a checkout of [OpenOFDM 4790ad2](https://github.com/fpvdangy/dji-goggles-3-dangy-ofdm/tree/4790ad2bd8a533cefb4eb6c18c078f6cf300b849). Set `OPENOFDM` to that checkout. It defaults to a sibling directory named `ceva-openofdm`. [offline.py](offline.py) checks the three required source files by SHA-256 before import. These tests assemble and simulate isolated instructions in memory. They produce no firmware and need no device.

```sh
here=simulator/experiments/dual/ceva
for kernel in lag_sim product/product product/fast tone/tone window/window blend/blend constants chain; do
    python3 -B "$here/$kernel.py" || exit 1
done
cc -O3 -Wall -Wextra -Werror -std=c11 "$here/lag_test.c" -o /tmp/dual-lag && /tmp/dual-lag
cc -O3 -DDUAL_NO_AVX2 -std=c11 "$here/lag_test.c" -o /tmp/dual-lag-sse && /tmp/dual-lag-sse
cc -O3 -DDUAL_SCALAR -std=c11 "$here/lag_test.c" -o /tmp/dual-lag-c && /tmp/dual-lag-c
```

## Work per 1,920 samples

| Primitive | Setup + body packets | Code bytes | Active table bytes |
|---|---:|---:|---:|
| [Fixed-scale product](product/README.md) | 31 + 1,800 | 280 | 192 |
| [Second angle](lag_sim.py) | 15 + 5,340 | 404 | 512 |
| [Four-sample tone](tone/README.md) NTSC / PAL | 26 + 1,064 / 1,062 | 342 | 1,024 / 1,280 |
| [Six-group window](window/README.md) | 33 + 3,360 | 632 | 448 |
| [Full blend](blend/README.md) | 33 + 960 | 296 | 512 |
| **Sum of separate tests** | **12,662 / 12,660** | **1,954** | **2,688 / 2,944** |

These are issued instruction packets from a strict software simulator. The sum includes each listed setup once. Exact per-lane normalization brings that sum to 26,038 / 26,036. Two scales cost 14,402 / 14,400. The picture sweep uses one scale within each piece and separate history handling for the first five angles. The angle test begins with signed lanes already in registers. No conversion from packets to microseconds is justified here.

[chain.py](chain.py) passes actual simulated outputs into the next kernel. It verified 15,360 lag, weight and increment triples against compiled scalar C at both standards and all four gain settings, including a different previous gain. Python bridges the lane permutations, expands the weights, handles the five initial products and repairs boundary groups and the three clamped end windows. The test supplies offset-corrected primary increments as inputs. Those bridges and the primary path have no packet budget in this sum.

[constants.py](constants.py) regenerates all five tables from 296 bytes for both standards using symmetry and repeated literals. It verifies every tip from 33 through 51. With code, the compact representation takes 2,250 bytes before the expansion routine, alignment, gain dispatch or other integration code. The PC performs expansion. Running the kernels still requires the expanded constants and scratch. Each simulator has its own memory map.

## Integration requirements

Keep #49 and the spatial gate on the control processor. Reuse the primary RF worker's local I/Q and FM data in small tiles. Reconcile the different lane orders and carry enough history for each 24-sample window. Preserve offset measurement on the unrepaired phase and apply the correction before the blend. Return a single stream of FM increments. Sending a second stream or waiting for a separate job would change the transport and deadline assumptions. Partial strength, bypass, sync and picture correction also need an integration budget.

The current tests do not model a complete radio worker, transport, memory contention, stalls on silicon or panel timing. A device trial would need a measured worst-case deadline including publication, immediate independent fallback and tested recovery. This experiment makes no device changes.

## Second FM angle

[lag.h](lag.h) converts a signed complex product to a phase byte. It folds the signs about the upstream half-cell origin and accepts either normalized or fixed-scale pairs. Thirteen magnitude bits leave space for the initial 45° sum and difference and six CORDIC turns. [lag_sim.py](lag_sim.py) exercises both forms. It keeps six angle corrections in registers across groups and drops the final unused coordinate updates. The angle calculation runs on 32 pairs per group. It leaves at least four packets between the initial difference and the first sign test.

The strict simulator matched compiled C on 12,544 pairs including rails, a phase sweep and deterministic random dot and cross products. The mean absolute circular error was 0.388 phase steps, with a peak of 1.126, relative to `atan2(q + 0.5, i + 0.5)`. One turn is 256 steps. The CPU batch test also compares [lag_simd.h](lag_simd.h) against scalar C on 2,916 pieces, including tails, unaligned pointers, clipped and tiny signals.

On x86 with GCC or Clang the host checks for AVX2 once per batch and uses SSE2 for groups of eight when available. Other platforms use scalar C. Every path consumes the same samples, through the next sample at most, within the existing channel filter window. `DUAL_NO_AVX2` and `DUAL_SCALAR` select the fallback paths for parity checks.

The fixed-scale test matched the C model on another 16,384 pairs. Against the unshifted product angle, full-range random IQ8 had 0.394 mean and 8.117 maximum circular steps of error. For the stress case with each input between -3 and +2, the mean was 34.020 and maximum 70.000 on nonzero products. Fixed scaling can erase nearly silent products. The lab uses this as a secondary estimate only. Keep this tradeoff in mind for recordings with unusual gain behaviour.

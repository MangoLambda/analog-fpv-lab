# Full-strength FM blend

Run the [standalone simulator check](blend.py) from the lab root after the [parent setup](../README.md).

```sh
python3 -B simulator/experiments/dual/ceva/blend/blend.py
```

The kernel consumes the signed primary FM increment `d` **after offset correction**, the signed second estimate `lag`, and the expanded confidence `w`. Inputs are three planes of signed 16-bit values. Each confidence is shared across an aligned group of four samples. The sync deviation `tip` is constant per batch. This kernel covers the full weak-signal blend, `mix == 256`.

The [lab receiver](../../dual.c) accumulates phase corrections. For an output stream of increments, add the current correction to `d` directly. At full strength the result simplifies exactly to

```text
a = 5*lag + 22*d + 32*tip
fm = -tip + ((a*(128-w) + 2048) >> 12)
```

A complex multiply by a real factor scales both signed halves of each 32-bit lane. The initial factors 5 and 22 are in Q10. Each pair of adjacent samples then shares one real factor `128-w`. The product shifts right by 10. Adding `2-4*tip` and taking bits 2 through 9 gives the rounded signed byte. The arithmetic fits within signed halfwords for signed byte inputs, weights 0 to 128 and tips 33 to 51. Each 64-byte output tile pairs sample 0 with 32, 1 with 33 and so on, matching the existing FM interleave.

## Simulator result

The strict simulator matched the original scalar formula for 103,680 increments. The fixtures cover all 65,536 signed-byte pairs, every combination of both input rails with all 129 integer weights and 19 tips, plus seeded random cases. They sample the larger joint input space.

| Setup packets | Loop packets per 1,920 | Total packets | Code bytes | Constant bytes |
| ---: | ---: | ---: | ---: | ---: |
| 33 | 960 | 993 | 296 | 512 |

The count includes vector setup, constant and plane reads, products, rounding, packing and stores. Code bytes exclude the simulator halt and padding. The simulation starts with expanded inputs and prepared tip constants. Offset tracking, confidence and lag generation, expansion, partial-strength blending, history across a bypass, packet validation and transfer are outside this kernel. The result gives no device timing estimate. A deployment would also have to preserve the lab's offset-correction order.

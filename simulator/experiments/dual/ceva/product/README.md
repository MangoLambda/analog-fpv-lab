# Lag products before angle extraction

Use the [offline test environment](../README.md) and run from the lab root.

```sh
python3 -B simulator/experiments/dual/ceva/product/product.py
python3 -B simulator/experiments/dual/ceva/product/fast.py
```

Each strict simulator run consumes 1,923 signed complex inputs and produces 1,920 lag products. Inputs are combined IQ8 values expanded by `7-up` bits. Each output sees offsets −2 through +1 relative to the usual three-sample filter centre. The extra three inputs fit within existing history and the current piece. Real and imaginary outputs occupy separate planes, each group in order 0, 16, 1, 17, …, 15, 31. A consumer must preserve that order or undo the permutation.

| Product front end | Verified pairs | Setup packets | Body packets per 1,920 | Code bytes | Constant bytes |
|---|---:|---:|---:|---:|---:|
| Exact per-lane scaling | 32,640 | 27 | 15,180 | 1,290 | 512 |
| Single scale | 38,400 | 31 | 1,800 | 280 | 192 |
| Two scales | 38,400 | 31 | 3,540 | 410 | 192 |

The [exact path](product.py) quarter-scales each pair sum. Each product is divisible by 16. Two complex multiplies at different output shifts recover every significant bit. Five masked shifts normalize each pair before the six-turn CORDIC. The test checks both components against the [independent normalization model](../lag_sim.py) across all four gain shifts, including changing gain, small inputs and saturation. The simulator accepts consecutive changes of multiplier shift. Hardware behaviour is unverified.

The [fast paths](fast.py) require constant gain over the four samples. Form the two adjacent IQ8 sums `x + jy` and `u + jv`. Compute `r = xu + yv`, `s = xv − yu`. Single scale feeds `(r >> 4, s >> 4)` directly to the angle body. Two scales use `(r, s)` instead when both shifted values fall in [−256, 255]. The second multiply scales both operands by four to cancel its fixed right shift. Tests compare both planes against the corresponding scalar formulas across all gain shifts, tiny products and both rails. These cheaper approximations require separate picture evaluation. Any window spanning a gain change needs separate handling.

Counts include loads, pair sums, products, scaling, stores and loop control. They exclude angle extraction, transport, boundary repair, output reordering and integration with the rest of the worker. They measure issued instruction packets in isolated simulations. They establish no hardware deadline.

# Antenna subset selection

On steady reception, compare #49's smoothed receiver noise estimates. A single arm must exceed the second noisiest by a factor of 1.85 for 24 pieces after initial detection. Drop its contribution and normalize the remaining three weights in the current phase frame. The original four-arm estimator stays active throughout. This is an ablation to test whether hard rejection helps more than soft noise weighting.

The unequal-noise [comparison](../../../docs/flight/README.md) did not justify the loss of diversity in the guarded path. This trial shares the [spatial helpers](../covmrc/spatial.h).

```sh
python3 simulator/lab/run.py --trial simulator/experiments/subset --strength 1 --preset clean --array-profile unequal --cnr 8
python3 simulator/lab/check.py --trial simulator/experiments/subset
```

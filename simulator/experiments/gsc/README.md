# Generalized sidelobe canceller

The GSC protects a unit direction d estimated from the channel centre. The blocking projection of R d onto the subspace orthogonal to d supplies one cancellation direction. A loaded scalar least-squares step subtracts that direction with a bounded gain. R is the edge covariance. Large snapshot vectors are jointly rescaled to limit their effect without changing inter-arm phase.

It uses only the current block and past steering statistics. A distinct interferer is essential. Centre leakage can make the protected direction wrong. The experiment uses [common covariance helpers](../covmrc/spatial.h) and falls back on motion or poor separation. Check individual PAL and fast-fade results alongside aggregate error.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/gsc --strength 1 --preset clean \
  --array-profile spatial --interference .95 --cnr 10 --mhz 20
python3 simulator/lab/check.py --trial simulator/experiments/gsc
```

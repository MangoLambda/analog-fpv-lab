# Regularized MVDR and linear MMSE direction

Use the [same detector and phase convention as covariance-aware MRC](../covmrc/). Replace the rank-one approximation with a four-channel Hermitian Cholesky solve. For estimated steering vector `d` and edge covariance `R`, the weight direction is

```
w = (R + 0.035 trace(R) I)^(-1) d
```

Under a single narrowband wanted component, adding its rank-one covariance to the loaded interference model rescales this vector by a positive scalar. MVDR's unit-response normalization and the corresponding linear MMSE weights therefore give the same direction here. CP normalization fixes the gain before quantization. This is one blind estimator with a proxy for the interference covariance. It does not use a known transmitted waveform or claim an independent supervised MMSE result.

The principal risk is cancelling the wanted signal when the proxy leaks. Compare both bandwidths with the [guarded receiver](../adaptive/). Run from the repository root.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/mvdr --strength 1 \
  --preset clean --array-profile spatial --cnr 10 --interference .95 --mhz 20 --seed 1337
python3 simulator/lab/check.py --trial simulator/experiments/mvdr
```

See the [paired results](../../../docs/antenna/README.md).

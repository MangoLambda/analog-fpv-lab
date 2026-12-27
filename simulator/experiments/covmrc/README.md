# Covariance-aware MRC

The original #49 sum is the fallback and phase reference. A rolling average of normalized weight outer products measures spatial stability independently of FM phase. At least 40 blocks of history and squared Frobenius norm above 0.80 are required. History accumulates while the ordinary output continues.

An asymmetric high-frequency excess triggers decimated three-sample centre and edge covariance estimates. A coherent edge source with a direction distinct from the centre can be attenuated. The rank-one model estimates an isotropic residual from the remaining eigenvalues and shrinks the projection of the wanted direction onto the interferer. We rotate the weights into #49's phase, mix, quantize and apply the CP byte combiner to the original block. The estimator filters never enter the output sample path.

This approximation can mistake wanted energy for interference. The [guarded variant](../adaptive/) disables spatial cancellation for 10 MHz after a weak PAL regression. Keep this directory with the trials that include its shared headers.

From the repository root, run

```sh
python3 simulator/lab/run.py --trial simulator/experiments/covmrc --strength 1 \
  --preset clean --array-profile spatial --cnr 10 --interference .95 --mhz 20 --seed 1337
python3 simulator/lab/check.py --trial simulator/experiments/covmrc
```

See the [paired results](../../../docs/antenna/README.md).

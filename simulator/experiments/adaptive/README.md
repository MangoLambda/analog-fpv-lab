# Guarded four-antenna receiver

The starting point for low-latency PC evaluation is the [MVDR experiment](../mvdr/) limited to 20 MHz NTSC. At 10 MHz or on PAL the adapter returns immediately. In the enabled mode it needs sustained steering stability, edge asymmetry, inter-antenna correlation and spatial separation. It also checks how well the instantaneous centre direction matches the rolling projector. An overlap below 0.80 vetoes the correction even while the historical direction still looks stable. Both modes keep a running #49 combiner. The callback never waits for a future piece, queues a line or carries a second video decoder.

The restrictions are deliberate. A 10 MHz development case lost half its valid fields with spatial cancellation. On 20 MHz PAL, a one-line timing shift severely damaged a seed despite valid lock. Standard and bandwidth are operator settings supplied at reset. Unknown modes should use upstream. The [echo experiment](../fsmrc/) is separate because better envelope statistics sometimes coincided with worse field lock. Keep the shared [covariance headers](../covmrc/) with this folder.

From the repository root, run

```sh
python3 simulator/lab/run.py --trial simulator/experiments/adaptive --strength 1 \
  --preset clean --array-profile spatial --cnr 10 --interference .95 --mhz 20 --seed 1337
python3 simulator/lab/check.py --trial simulator/experiments/adaptive
```

See the [paired results and timing limits](../../../docs/antenna/README.md).

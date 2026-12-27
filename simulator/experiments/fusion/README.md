# Guarded reception

B starts with a separate instance of the pinned #49 combiner. The operator selects the video standard and bandwidth. The lab does not tell the trial which channel, recording, seed, motion, impulse schedule or CNR is in use.

On NTSC the receiver monitors short-term steering concentration and a second spatial history updated every eight pieces. Agreement of short and long SNR estimates and sustained direction stability qualify intervention. Qualification consumes at least 313 pieces while continuing to emit the original sum. The second check was added after brief coherence in moving urban reflections fooled the first.

* At 20 MHz only, a sufficiently distinct edge interferer can trigger [loaded spatial cancellation](../mvdr/). The original bytes are already available on any veto.
* With sufficient signal, a piece that did not use cancellation can receive [FM impulse repair](../fmguard/) at either width. Previous repair rotations stay constant when returning to the unmodified frequency increments.
* PAL always uses #49. Attempts to change weights or increments on PAL could move sync or lose lock. The tracker, equalizers and picture cleanup remain independent trials.

The two arms have identical output cadence. Their host meters include IQ filtering through phase correction. A receiver may still miss its real-time deadline if the computation takes too long. See [the results](../../../docs/flight/README.md).

```sh
python3 simulator/lab/run.py --trial simulator/experiments/fusion --strength 1 --preset clean \
  --cnr 10 --array-profile spatial --interference .95 --mhz 20 --fields 36
python3 simulator/lab/check.py --trial simulator/experiments/fusion
```

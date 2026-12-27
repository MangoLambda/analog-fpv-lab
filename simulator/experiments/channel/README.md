# Adaptive channel filter

This experiment replaces the upstream seven-tap low-pass response on weak reception after steering qualification. It uses the same I/Q history, the same three-sample delay and the upstream phase lookup. The strength slider interpolates the side taps, keeping unity DC gain. A retuned response can reject noise and attenuate wanted video sidebands at the same time.

This is a diagnostic trial. It lost lock and reduced detail in some moving channels, so it stays out of [fusion](../fusion/). Both RF timers include filtering and phase extraction.

```sh
python3 simulator/lab/run.py --trial simulator/experiments/channel --strength 1 --preset clean --cnr 4 --mhz 20
python3 simulator/lab/check.py --trial simulator/experiments/channel
```

# Weak signal recovery

Select **Weak signal recovery** in Analog FPV Lab. Try the moving chart, NTSC, 10 MHz, standard array, clean preset with CNR set to −1 dB, seed 92357, 24 intervals and 100% strength. Use **Run benchmark**. The live single-signal player cannot run an antenna adapter. At zero strength both sides use the original receiver.

For the [paired results and reproduction commands](../../../docs/rescue/README.md), use the separately labelled reference timing diagnostic. The ordinary player and native benchmark keep the original scoring path, including its PAL timing bias.

## Signal path

1. The CP runs the original four-input #49 MRC, gain controller and direction estimator on every piece. The [shared unified engine](../unified/README.md) preserves its direct term and conditionally adds the two-band frequency-selective correction, loaded MVDR and blind MMSE residual. Its two-tap echo equalizer can only address short multipath. Rejection retains the CP sum.
2. The new guard checks instantaneous steering against the long spatial history and rejects sharp power changes. A sharp change inhibits the additional stages for 32 pieces, with immediate output throughout. A slow reflected path can fail the spatial correction test yet still qualify for FM recovery. The older `veto` counter covers the spatial test. The additional `soft_fm`, `sync_enabled` and `rows_enabled` counters count enabled pieces, not altered pixels.
3. For a weak stable signal, gather two-sample differential phase evidence on each of the four raw antennas before phase information disappears. Pool by energy and compare with the expected negative sync deviation. This evidence adjusts confidence in a 24-sample tone measurement on the coherent sum. It does not dictate line positions. The detector uses approximate analogue FM deviations. Camera deviation, tuning error and frequency drift need verification on recorded IQ.
4. Blend the channel filter at the original three-sample centre. Mix a second, two-sample discriminator with conventional FM increments, weighting observed sync tips separately. The upstream offset estimator receives the filtered phase before repair. The phase correction accumulates modulo 256 so turning off the correction preserves the next increment. Counters, rotation and estimates reset on sample loss.
5. During vertical blanking the decoder can revise its line origin from a complete five- or six-pulse train with quiet shoulders. It needs valid lock, standard and period estimates. It cannot create lock or a field completion. A corrected parity vote replaces the first vote before any row goes out.
6. At moderate noise the picture stage repairs isolated click marks and smooths flat patches. At very low confidence it estimates luma from the current and preceding raw decoded row, with an edge veto. It never reads a later row, the clean picture, or the display's temporally held pixels.

Sample positions inside an already received piece can affect earlier outputs in that same piece. No additional piece, line or field must arrive. In the offline simulator the RF generator can run ahead, so the stream receives a flag byte indexed to its own piece. A misaligned post-gap piece bypasses the dependent sync and picture operations. The estimates have no access to the simulator's CNR, channel profile, truth, or future pieces.

## Verification

```sh
python3 simulator/lab/check.py --trial simulator/experiments/rescue
python3 simulator/lab/rescue_report_test.py
python3 simulator/experiments/rescue/registration.py
```

`rescue_test.c` tests both IQ strides, the sign of the raw-arm differential measurement, saturated input, short tails, phase continuity, reset and row split invariance. `checks.py` exercises bypass, clean input, weak recovery, rapid fading and gaps. `ablate.py` removes each component in turn. The saved comparisons also check the pinned #49 digest.

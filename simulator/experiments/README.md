# Adding an experiment

Analog Lab runs two independent receivers on identical samples. By default A and B both run upstream. Selecting an experiment changes B. Synthetic inputs also have a separate clean reference for scoring. Recorded IQP1 samples have no clean reference.

## Try it in five minutes

1. Stop the lab. Copy the entire [example folder](../lab/example/) to `simulator/experiments/example/`. You should have `experiments/example/experiment.json` directly inside the new folder.
2. Use your usual [Start launcher](../README.md#start-with-docker). Select **Monochrome example**, the moving chart and the clean preset.
3. Set **Desaturation** to 0% and click **Run benchmark**. The changed interval count should be zero. Repeat at 100%. B should be gray while A retains color. The live player labels each side. Only the saved experiment report randomizes the playback order.
4. Compare the latency table too. Even with identical pixels at 0%, a whole-field method can wait for the rest of the field before releasing its first lines.

The server scans `simulator/experiments/*/experiment.json` when it starts. The first comparison compiles the selected method locally. Stop and start again after edits to rebuild the Docker image and clear cached binaries. Only run trusted C sources.

## Make it yours

Rename the copied folder and set `id` in [experiment.json](../lab/example/experiment.json) to match. For example, use `noise-reduction` in both places. Replace the display name and description. Use 1–48 lowercase letters, digits, underscores or hyphens, beginning with a letter. The ID `upstream` is reserved.

| File | What to change |
| --- | --- |
| `experiment.json` | Set the stage, methods, source filenames and optional strength slider. The UI reads this manifest automatically. |
| [experiment.h](../lab/example/experiment.h) | Connect your code to the receiver. Reset private state in `lab_reset`, including after a gap. |
| [mono.c](../lab/example/mono.c) | Replace the example with your algorithm. If you rename the file, update `sources` and the adapter. |
| `README.md` and tests | Explain what should improve, how to reproduce it and what could regress. |

Choose one processing stage. The strings below are the exact manifest values.

| Stage | Methods | Implementation |
| --- | --- | --- |
| `picture` | `["field"]` | Forward samples to upstream in `lab_process`. Apply the filter to a copy of the decoded field in `lab_picture`. |
| `packet` | `["packet"]` | Change how `lab_process` handles phase samples. Return the original picture from `lab_picture`. |
| `antenna` | `["antenna"]` | Implement `array_reset` and `array_process` via `experiment.h`. Change B's four-antenna combination before FM decoding. Both paths use the same native decoder. |
| `picture` | `["field", "rows"]` | Keep the field version and add [rows.h and rows.c](../lab/stream/README.md#integration). Direct comparison then runs the whole-field method on A and streaming on B. |

List local C filenames in `sources`. Headers and `rows.c` are handled separately. The streaming build compiles `rows.c` independently of the field sources. Picture and antenna experiments support one optional slider named `strength`. Its browser range is 0–100 and C receives 0–1. Without the slider the browser passes 1. No UI or Docker registration is required.

### Antenna comparisons

Use **Run benchmark** for antenna trials. The live player simulates a single FM path and stays off for this stage. The report can include playback. Both combiners get the same four-channel IQ samples, and zero strength bypasses the trial. Replay requires compact raw IQ8X4 in IQP1. Corrected PHASE8 has already discarded the separate antenna signals, so antenna trials disable phase export and replay.

An antenna adapter implements `array_reset(int pal, int bandwidth_mhz)` for the configured receiver mode and `array_process` with the signature in [the guarded experiment](adaptive/experiment.h). The runner calls reset at startup and on loss. Process gets the independent B copy of CP state, read-only packed raw IQ, sample count, word stride, DC correction, gain shift, prefilled 8-bit complex sum and strength. Return 1 after replacing the sum or 0 to keep it. Do not retain caller buffers. Emitting a shorter block or deferring samples is unsupported. The trial has no clean input, impairment profile or future piece.

The [unified receiver](unified/) exposes per-piece activity counters through the optional `LAB_ARRAY_METRICS` hook. The meter reads `uint32_t array_metrics(void)` once after each enabled trial piece. Bits 1, 2, 4, 8 and 16 indicate a full fit, FS-MRC, MVDR and MMSE contributions and a motion veto respectively. The meter counts the intersection of contributions before aggregation and clears counts after warmup. Existing adapters do not need a callback.

Native antenna experiments may also declare optional callbacks in their local `experiment.h`.

* `LAB_CHANNEL_FILTER` enables `array_filter` after loading signed I/Q. Return zero to use upstream. A replacement must produce the same number of phase bytes with the same three-sample centre delay and advance the shared history exactly once. See [channel](channel/).
* `LAB_PHASE_REPAIR` enables `array_phase` after phase and offset processing on B. The upstream offset estimator still observes the original phase. Avoid a new discontinuity when returning from increment repair. See [fmguard](fmguard/).
* `LAB_RF_STATE` associates an adapter's flag byte with each B piece. Use `array_flags` after RF processing and `array_sync` during blanking. Together with `LAB_RF_ROWS`, this selects `array_rows_state` with read-only source lines and the flag for the current piece. See [weak signal recovery](rescue/).
* `LAB_RF_ROWS` enables `array_rows` after a packet releases decoded lines and before they enter the original scaler. Read only the supplied packet and available lines. Modify only the newly released lines. See [restore](restore/).

The first two hooks include channel filtering through phase correction on **both** sides of the RF meter (`includes_phase=1`). Otherwise the RF meter covers combining. Row work is in `timing.csv` under `trial_us`. Active block counts cover RF interventions only. Repeated phase rotations that preserve increments can persist after an intervention.

For synthetic runs choose an [array profile](../lab/rf/PROFILES.md) in benchmark settings or pass `--array-profile` to `run.py` or `matrix.py`. Values are `standard` (default), `unequal`, `fast`, `fast600`, `spatial`, `spatial-fast`, `echoes` and `collinear`. Repeat either command with the same seed, profile and settings and omit `--trial` and `--method` for a baseline check.

`antenna.csv` gives block counts, sample counts, total elapsed host time, active block counts, P99 and peak per-block time. The report and summary show B−A combining time per block and per millisecond of RF. The phase-to-row delay model excludes this work. Neither measurement predicts latency on the goggles.

## Verify your change

For picture and packet trials the live player uses the same adapter and sources as the native field or packet method. Set the optional `preview_metric` to `luma` (default), `chroma` or `large` for the live graph. A picture adapter must process a copy in `lab_picture`. Only the native benchmark runs streaming or antenna methods. Keep preview sources freestanding for Clang's wasm32 target. A failed preview build still allows native runs.

From the repository root, with Docker running and the example copied, run these commands. Replace `example` with your folder ID for your own trial.

```sh
docker compose -f simulator/compose.yaml run --rm --build -T lab python3 simulator/lab/run.py --trial simulator/experiments/example --preset clean --fields 12 --strength 0 --out /tmp/demo
docker compose -f simulator/compose.yaml run --rm -T lab python3 simulator/lab/run.py --trial simulator/experiments/example --preset clean --fields 12 --strength 1 --out /tmp/demo
```

Each command prints scores and removes its temporary container. For saved reports use the browser. Repeat with `--pal`, a weak preset and `--gap 4 15360` to exercise PAL, noise and missing samples. Compare matched intervals, picture error and modeled row latency together. A positive B−A delay means B took longer. See [scoring and timing](../lab/README.md) for interpretation.

For an integration test, pass the trusted folder to `python3 simulator/lab/check.py --trial simulator/experiments/example`. The runner verifies upstream isolation and, where supported, consistency between field, streaming and comparison runs. An optional `checks.py` in that folder defines `verify(test, sample, result, fields)`. Use the unittest assertions on `test` and call `sample("unique-tag", "--fields", 12)` for additional cases. The default result and field records cover 14 breakup intervals. Streaming trials can also define `verify_rows(test, streaming, comparison, fields, pal)` for method-specific expectations. The test command executes this Python code only for explicit trial paths. Browser discovery never imports it.

If the trial is missing, check the directory depth and the [manifest validator](../lab/experiments.py). A missing manifest is skipped. Invalid manifests produce warnings. Compilation errors appear when running the selected method.

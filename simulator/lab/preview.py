# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the lightweight live player from the same manifest as a native trial."""
import os
import subprocess
from pathlib import Path

import experiments

HERE = Path(__file__).resolve().parent
PREVIEW = HERE / "preview"
EXPORTS = ("sim_input", "sim_output", "sim_stats", "sim_reset", "sim_step", "sim_render", "draw_target")


def build(trial, output):
    # The live player receives a single FM path. Streaming schedules and
    # separate antenna inputs are available only in the native benchmark.
    args = []
    if trial is not None:
        trial = trial.resolve()
        spec = experiments.manifest(trial)
        if spec["stage"] == "antenna":
            raise ValueError("antenna experiments require the native benchmark")
        args.extend(["-DLAB_TRIAL", "-I", trial])
        if spec["stage"] == "picture":
            args.append("-DLAB_PICTURE_ONLY")
        args.extend(trial / name for name in spec["sources"])
    subprocess.run([
        os.environ.get("CLANG", "clang"), "--target=wasm32", "-nostdlib", "-ffreestanding",
        "-DCVBS_OUT_YUV", "-DIQP_NO_STDINT", "-DSIM_PREVIEW", "-std=c11", "-O3",
        "-mbulk-memory", "-ffp-contract=off", "-I", PREVIEW, "-Wl,--no-entry",
        "-Wl,--strip-all", "-Wl,--allow-undefined", "-Wl,-z,stack-size=262144",
        *("-Wl,--export=" + name for name in EXPORTS),
        PREVIEW / "engine.c", HERE / "target.c", HERE.parent / "channel.c", HERE.parents[1] / "mod/view/fm_cvbs_demod.c",
        *args, "-o", output,
    ], check=True)

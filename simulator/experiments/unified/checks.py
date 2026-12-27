# SPDX-License-Identifier: AGPL-3.0-or-later
"""Regression checks for the joint receiver and its #49 fallback."""
from pathlib import Path
import subprocess
import tempfile

import run


def verify(test, sample, result, fields):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "kernel"
        for extra in ([], ["-DUNIFIED_SCALAR"]):
            subprocess.run([run.compiler(), *run.FLAGS, *extra, Path(__file__).with_name("kernel_test.c"),
                            "-lm", "-o", exe], check=True)
            subprocess.run([exe], check=True)

    common = ["--preset", "clean", "--seed", 1337, "--fields", 6, "--warmup", 6, "--strength", 1]

    def compare(tag, *options):
        data, rows = sample(tag, *common, *options)
        test.assertGreater(data["matched"], 0, tag)
        test.assertEqual(data["antenna"]["A"]["active_blocks"], 0, tag)
        for side in "AB":
            timing = data["timing"][side]
            test.assertEqual(timing["buffer_max_us"], 0, tag)
            test.assertEqual(timing["blocked_rows"], 0, tag)
        return data, rows

    def fallback(tag, *options):
        data, rows = compare(tag, *options)
        test.assertEqual(data["changed"], 0, tag)
        test.assertEqual(data["antenna"]["B"]["active_blocks"], 0, tag)
        for method in ("fs", "mvdr", "mmse", "joint"):
            test.assertEqual(data["array_metrics"][method], 0, (tag, method))
        # Compare every observation, including unlocked intervals. Host execution
        # times may vary even when all samples and lock transitions agree.
        for a, b in zip(rows[::2], rows[1::2]):
            for key in a.keys() - {"path", "latency_us"}:
                test.assertEqual(a[key], b[key], (tag, a["interval"], key))
        return data

    rapid = ["--array-profile", "fast600", "--cnr", 8, "--fade", 1]
    onset = ["--array-profile", "spatial-fast", "--cnr", 12, "--fade", 1,
             "--interference", .8, "--echo", .12, "--acquire-clean"]
    for tag, options in (
        ("rapid-ntsc", ["--mhz", 10, *rapid]),
        ("rapid-pal", ["--pal", "--mhz", 20, *rapid]),
        ("onset-ntsc", ["--mhz", 20, *onset]),
        ("onset-pal", ["--pal", "--mhz", 10, *onset]),
    ):
        data = fallback(tag, *options)
        test.assertGreater(data["array_metrics"]["veto"], 0, tag)

    spatial = ["--mhz", 20, "--array-profile", "spatial", "--cnr", 10, "--interference", .95]
    bypass = fallback("off", *spatial, "--strength", 0)
    test.assertFalse(any(bypass["array_metrics"].values()))

    # Interrupt an already qualified stream. Two fields cannot refill the
    # long steering history. Pre-gap imagery can persist in the decoder.
    gap, _ = compare("interrupted", *spatial, "--fields", 2, "--gap", 1, 15360)
    test.assertEqual(gap["matched"], 1)  # Lock returns in the first full interval.
    test.assertEqual(gap["antenna"]["B"]["active_blocks"], 0)
    test.assertEqual(gap["array_metrics"]["estimated"], 0)
    test.assertGreater(gap["array_metrics"]["veto"], 0)
    for side in "AB":
        test.assertEqual(gap["timing"][side]["lost_samples"], 15360)

    # Independently confirm all three corrections reached the same #49
    # filter after fixed-point rounding, in each standard and bandwidth.
    for standard, mhz, seed in (("NTSC", 10, 1337), ("NTSC", 20, 1337),
                                ("PAL", 10, 6607), ("PAL", 20, 6607)):
        tag = f"joint-{standard}-{mhz}"
        data, _ = compare(tag, "--seed", seed, "--warmup", 10, "--fields", 16,
                          "--array-profile", "spatial", "--cnr", 20, "--echo", .6,
                          "--interference", .95, "--mhz", mhz, *(["--pal"] if standard == "PAL" else []))
        counts = data["array_metrics"]
        test.assertGreater(counts["joint"], 0, tag)
        test.assertGreater(data["changed"], 0, tag)
        for name in ("fs", "mvdr", "mmse"):
            test.assertLessEqual(counts["joint"], counts[name], tag)
            test.assertLessEqual(counts[name], counts["estimated"], tag)
        test.assertEqual(data["A"]["valid"], data["B"]["valid"], tag)
        if standard == "NTSC":
            for metric in ("y_mae", "uv_mae"):
                test.assertLess(data["B"]["paired"][metric], data["A"]["paired"][metric], tag)

    # A shorter PAL acquisition guard shifted sync on this mixed channel.
    fallback("pal-lock", "--pal", "--mhz", 10, "--seed", 8543, "--warmup", 10, "--fields", 16,
             "--array-profile", "spatial", "--cnr", 20, "--echo", .6, "--interference", .95)

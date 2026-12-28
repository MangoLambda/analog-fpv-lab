# SPDX-License-Identifier: AGPL-3.0-or-later
"""Trusted checks for dual FM, bypass and recovery."""
from pathlib import Path
import subprocess
import tempfile
import run
import sensitivity


def verify(test, sample, result, fields):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "kernel"
        subprocess.run([run.compiler(), *run.FLAGS, Path(__file__).with_name("dual_test.c"),
                        run.ROOT / "mod/view/iqlp.c", "-lm", "-o", exe], check=True)
        subprocess.run([exe], check=True)
        subprocess.run([run.compiler(), *run.FLAGS, Path(__file__).parent / "ceva/lag_test.c",
                        "-o", exe], check=True)
        subprocess.run([exe], check=True)

    def compare(tag, *opts):
        data, rows = sample(tag, "--preset", "clean", "--strength", 1, "--fields", 8,
                            "--warmup", 12, "--seed", 1337, *opts)
        for side in "AB":
            test.assertEqual(data["timing"][side]["buffer_max_us"], 0)
            test.assertEqual(data["timing"][side]["pending_peak"], 0)
        test.assertEqual(data["antenna"]["A"]["active_blocks"], 0)
        return data, rows

    for width in (10, 20):
        base = ("--mhz", width)
        bypass, rows = compare(f"bypass-{width}", *base, "--cnr", 0, "--strength", 0)
        test.assertTrue(sensitivity.identical_intervals(rows))
        test.assertEqual(bypass["antenna"]["B"]["active_blocks"], 0)
        weak, rows = compare(f"weak-{width}", *base, "--cnr", 0)
        test.assertGreater(weak["array_metrics"]["soft_fm"], 0)
        test.assertGreater(sensitivity.rates(rows[1::2])[0], sensitivity.rates(rows[::2])[0])
        rapid, rows = compare(f"rapid-{width}", *base, "--array-profile", "fast600",
                              "--fade", 1, "--cnr", 2, "--pal")
        test.assertTrue(sensitivity.identical_intervals(rows))
        test.assertEqual(rapid["changed"], 0)
        for name in ("soft_fm", "sync_enabled", "rows_enabled"):
            test.assertEqual(rapid["array_metrics"][name], 0)
        clean, rows = compare(f"clean-{width}", *base, "--pal")
        test.assertEqual(clean["changed"], 0)
        test.assertTrue(sensitivity.identical_intervals(rows))
        gap, rows = compare(f"gap-{width}", *base, "--cnr", 2, "--gap", 3, 15360)
        test.assertEqual(gap["timing"]["B"]["lost_samples"], 15360)
        test.assertEqual(rows[5]["valid"], "0")
        test.assertEqual(rows[5]["lost"], "15360")

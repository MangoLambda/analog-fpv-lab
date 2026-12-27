# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check signal gating, output quality, detail retention and buffering."""
from pathlib import Path
import subprocess
import tempfile

import run


def verify(test, sample, result, fields):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "lines"
        subprocess.run([run.compiler(), *run.FLAGS, Path(__file__).with_name("lines.c"),
                        "-o", exe], check=True)
        subprocess.run([exe], check=True)
    common = ["--warmup", 8, "--fields", 6, "--seed", 1337, "--strength", 1]
    for width in (10, 20):
        data, _ = sample(f"weak-{width}", *common, "--mhz", width, "--preset", "weak")
        test.assertEqual(data["matched"], 6)
        test.assertEqual(data["changed_matched"], 6)
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        test.assertEqual(data["antenna"]["B"]["active_blocks"], 0)
        test.assertGreater(data["timing"]["B"]["trial_calls"], 0)
        a, b = (data[path]["paired"] for path in "AB")
        test.assertLess(b["y_mae"], .96 * a["y_mae"])
        test.assertLess(b["uv_mae"], a["uv_mae"])
        for metric, allowance in (("edge_pct", .4), ("osd_pct", .1), ("wire_pct", .1)):
            test.assertGreaterEqual(b[metric], a[metric] - allowance)
    clean, _ = sample("pal-gap", *common, "--pal", "--preset", "clean", "--mhz", 10,
                      "--gap", 3, 15360)
    test.assertGreater(clean["matched"], 0)
    test.assertEqual(clean["changed"], 0)
    test.assertEqual(clean["timing"]["B"]["lost_samples"], 15360)
    bypass, _ = sample("zero", *common, "--preset", "weak", "--strength", 0)
    test.assertEqual(bypass["changed"], 0)
    test.assertEqual(bypass["timing"]["B"]["trial_calls"], 0)

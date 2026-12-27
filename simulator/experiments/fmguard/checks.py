# SPDX-License-Identifier: AGPL-3.0-or-later
"""Impulse rejection, detail and low-confidence bypass on the moving chart."""
from pathlib import Path
import subprocess
import tempfile

import run


def verify(test, sample, result, fields):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "increments"
        subprocess.run([run.compiler(), *run.FLAGS, Path(__file__).with_name("increments.c"),
                        "-o", exe], check=True)
        subprocess.run([exe], check=True)
    common = ["--preset", "clean", "--warmup", 8, "--fields", 6, "--seed", 1337, "--strength", 1]
    for width, cnr in ((10, 16), (20, 60)):
        data, _ = sample(f"hits-{width}", *common, "--mhz", width, "--cnr", cnr, "--hits", 1200)
        test.assertEqual(data["matched"], 6)
        test.assertGreater(data["antenna"]["B"]["active_blocks"], 0)
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        a, b = (data[path]["paired"] for path in "AB")
        test.assertLess(b["large"], .8 * a["large"])
        test.assertLess(b["y_mae"], a["y_mae"])
        test.assertLess(b["uv_mae"], a["uv_mae"])
        test.assertGreater(b["edge_pct"], a["edge_pct"])
        fade, _ = sample(f"fade-{width}", *common, "--mhz", width, "--cnr", 6,
                         "--array-profile", "fast600", "--fade", 1)
        test.assertEqual(fade["changed"], 0)
        test.assertEqual(fade["antenna"]["B"]["active_blocks"], 0)
    strong, _ = sample("high-fade", *common, "--cnr", 20, "--array-profile", "fast600",
                       "--fade", 1, "--seed", 42)
    test.assertEqual(strong["changed"], 0)
    test.assertEqual(strong["antenna"]["B"]["active_blocks"], 0)
    clean, _ = sample("pal-gap", *common, "--pal", "--mhz", 10, "--gap", 3, 15360)
    test.assertGreater(clean["matched"], 0)
    test.assertEqual(clean["changed"], 0)
    test.assertEqual(clean["timing"]["B"]["lost_samples"], 15360)
    bypass, _ = sample("zero", *common, "--hits", 1200, "--strength", 0)
    test.assertEqual(bypass["changed"], 0)
    test.assertEqual(bypass["antenna"]["B"]["active_blocks"], 0)

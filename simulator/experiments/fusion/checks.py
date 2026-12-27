# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check both interventions and bypass for fast motion or unsupported modes."""
import matrix


def verify(test, sample, result, fields):
    common = ["--preset", "clean", "--seed", 1337, "--warmup", 10, "--fields", 12, "--strength", 1]
    for label, opts in (
        ("burst", ["--array-profile", "spatial", "--cnr", 10, "--interference", .95]),
        ("clicks", ["--hits", 1200, "--cnr", 16]),
        ("urban", ["--seed", 3179, "--fields", 16, "--array-profile", "flight-urban",
                   "--cnr", 8, "--echo", .7, "--fade", .55, "--interference", .7]),
        ("motion", ["--array-profile", "spatial-fast", "--cnr", 12, "--fade", 1, "--interference", .8]),
        ("pal", ["--array-profile", "flight-open", "--cnr", 16, "--fade", .25, "--echo", .30, "--pal"]),
    ):
        data, _ = sample(label, *common, "--mhz", 20, *opts)
        test.assertTrue(matrix.summary(label, data)["antenna_includes_phase"])
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        test.assertEqual(data["A"]["valid"], data["B"]["valid"])
        if label in ("motion", "pal", "urban"):
            test.assertEqual(data["changed"], 0)
            test.assertEqual(data["antenna"]["B"]["active_blocks"], 0)
        else:
            test.assertGreater(data["matched"], 0)
            test.assertLess(data["B"]["paired"]["large"], data["A"]["paired"]["large"])

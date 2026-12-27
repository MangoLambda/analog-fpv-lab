# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproducible positive and negative controls for the spatial combiner."""


def verify(test, sample, result, fields):
    common = ["--preset", "clean", "--strength", 1, "--fields", 14, "--warmup", 10, "--seed", 1337]
    for name, profile, cnr, level, fade in (
        ("reject", "spatial", 10, .95, 0),
        ("same-angle", "collinear", 10, .95, 0),
        ("fast", "fast600", 6, 0, 1),
        ("fading-jammer", "spatial-fast", 12, .8, 1),
    ):
        data, _ = sample(name, *common, "--array-profile", profile, "--cnr", cnr,
                         "--interference", level, "--fade", fade)
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        test.assertEqual(data["A"]["valid"], data["B"]["valid"])
        if name == "reject":
            test.assertEqual(data["matched"], 14)
            test.assertGreater(data["antenna"]["B"]["active_blocks"], 0)
            for metric in ("large", "y_mae", "uv_mae"):
                test.assertLess(data["B"]["paired"][metric], data["A"]["paired"][metric])
        else:
            test.assertEqual(data["changed"], 0)

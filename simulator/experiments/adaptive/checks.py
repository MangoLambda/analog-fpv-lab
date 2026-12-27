# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check spatial rejection and bypass under difficult reception."""


def verify(test, sample, result, fields):
    common = ["--preset", "clean", "--strength", 1, "--fields", 16, "--warmup", 10]
    data, _ = sample("burst", *common, "--mhz", 20, "--cnr", 10, "--array-profile", "spatial",
                     "--seed", 1337, "--interference", .95)
    test.assertEqual(data["matched"], 16)
    test.assertGreater(data["antenna"]["B"]["active_blocks"], 0)
    test.assertEqual(data["delta"]["buffer_mean_us"], 0)
    a, b = (data[k]["paired"] for k in "AB")
    for metric in ("large", "y_mae", "uv_mae"):
        test.assertLess(b[metric], a[metric])
    for label, options in (
        ("pal-shift", ["--mhz", 20, "--pal", "--cnr", 10, "--seed", 505, "--array-profile", "spatial",
                       "--interference", .95, "--warmup", 12]),
        ("narrow", ["--mhz", 10, "--pal", "--cnr", 6, "--seed", 517, "--array-profile", "spatial",
                    "--echo", .12, "--fade", .12, "--interference", .75]),
        ("fast", ["--mhz", 20, "--cnr", 12, "--array-profile", "spatial-fast", "--fade", 1,
                  "--interference", .8, "--echo", .12]),
    ):
        data, _ = sample(label, *common, *options)
        test.assertGreater(data["matched"], 0)
        test.assertEqual(data["changed"], 0)
        test.assertEqual(data["A"], data["B"])

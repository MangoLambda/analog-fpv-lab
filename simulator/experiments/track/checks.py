# SPDX-License-Identifier: AGPL-3.0-or-later
"""Focused sensitivity and steering checks."""


def verify(test, sample, result, fields):
    args = ["--preset", "clean", "--strength", 1, "--mhz", 20, "--seed", 1337,
            "--fields", 8, "--warmup", 8]
    signal, _ = sample("unequal", *args, "--cnr", 5, "--array-profile", "unequal")
    test.assertEqual(signal["matched"], 8)
    test.assertGreater(signal["antenna"]["B"]["active_blocks"], 0)
    test.assertEqual(signal["delta"]["buffer_mean_us"], 0)
    for metric in ("y_mae", "uv_mae"):
        test.assertLess(signal["B"]["paired"][metric], signal["A"]["paired"][metric])
    fading, _ = sample("fast", *args, "--cnr", 6, "--array-profile", "fast600", "--fade", 1)
    test.assertEqual(fading["changed"], 0)
    test.assertEqual(fading["antenna"]["B"]["active_blocks"], 0)

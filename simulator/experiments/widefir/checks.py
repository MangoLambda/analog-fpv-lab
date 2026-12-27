# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check echo correction on a stable link and fallback during fading."""


def verify(test, sample, result, fields):
    args = ["--preset", "clean", "--strength", 1, "--fields", 8, "--warmup", 8, "--seed", 1337]
    signal, _ = sample("short", *args, "--cnr", 20, "--echo", .6, "--mhz", 10)
    test.assertEqual(signal["matched"], 8)
    test.assertGreater(signal["antenna"]["B"]["active_blocks"], 0)
    test.assertEqual(signal["delta"]["buffer_mean_us"], 0)
    a, b = (signal[k]["paired"] for k in "AB")
    test.assertLess(b["large"], a["large"])
    test.assertGreater(b["edge_pct"], a["edge_pct"])
    fading, _ = sample("fast", *args, "--cnr", 12, "--array-profile", "fast", "--fade", 1, "--mhz", 20)
    test.assertEqual(fading["changed"], 0)
    test.assertEqual(fading["antenna"]["B"]["active_blocks"], 0)

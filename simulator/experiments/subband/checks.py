# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check a multipath benefit, detail retention and fallback on fast fading."""


def verify(test, sample, result, fields):
    args = ["--preset", "clean", "--warmup", 8, "--fields", 8, "--strength", 1, "--seed", 1337]
    data, _ = sample("short", *args, "--cnr", 20, "--echo", .6, "--mhz", 10)
    test.assertEqual(data["matched"], 8)
    test.assertGreater(data["antenna"]["B"]["active_blocks"], 0)
    test.assertEqual(data["delta"]["buffer_mean_us"], 0)
    a, b = (data[k]["paired"] for k in "AB")
    test.assertLess(b["uv_mae"], a["uv_mae"])
    test.assertGreater(b["edge_pct"], a["edge_pct"])
    fast, _ = sample("fast", *args, "--array-profile", "fast", "--cnr", 12, "--fade", 1, "--mhz", 20)
    test.assertEqual(fast["changed"], 0)
    test.assertEqual(fast["antenna"]["B"]["active_blocks"], 0)

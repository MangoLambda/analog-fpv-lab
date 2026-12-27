# SPDX-License-Identifier: AGPL-3.0-or-later
"""Focused checks for the native antenna stage."""


def verify(test, sample, result, fields):
    clean, _ = sample("flat", "--preset", "clean", "--mhz", 10, "--fields", 4, "--strength", 1)
    test.assertEqual(clean["changed"], 0)
    test.assertEqual(clean["antenna"]["B"]["active_blocks"], 0)

    # No additional packet or row hold. The probe needs enough independent
    # history to qualify the echo, then must reduce large errors and keep edges.
    for mhz in (10, 20):
        echo, _ = sample(f"echo-{mhz}", "--preset", "clean", "--cnr", 20, "--echo", .6,
                         "--mhz", mhz, "--seed", 1337, "--fields", 10, "--strength", 1)
        test.assertEqual(echo["matched"], 10)
        test.assertGreater(echo["antenna"]["B"]["active_blocks"], 0)
        test.assertEqual(echo["delta"]["buffer_mean_us"], 0)
        a, b = (echo[path]["paired"] for path in "AB")
        test.assertLess(b["large"], a["large"])
        test.assertGreater(b["edge_pct"], a["edge_pct"])

    # Short alignment alone lost lock with a rotating direct path and
    # strong reflection. Require an unchanged picture across all intervals.
    for bw, profile in ((20, "fast"), (10, "fast600")):
        data, _ = sample("motion-" + profile, "--preset", "clean", "--pal", "--cnr", 20,
                         "--array-profile", profile, "--fade", 1, "--echo", .6, "--seed", 1337,
                         "--fields", 14, "--warmup", 10, "--mhz", bw, "--strength", 1)
        test.assertGreater(data["matched"], 0)
        test.assertEqual(data["changed"], 0)
        test.assertEqual(data["antenna"]["B"]["active_blocks"], 0)

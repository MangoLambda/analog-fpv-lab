# SPDX-License-Identifier: AGPL-3.0-or-later
def verify(test, sample, result, fields):
    common = ["--mhz", 20, "--preset", "clean", "--strength", 1, "--fields", 7, "--seed", 1337]
    for profile in ("standard", "fast600"):
        data, _ = sample(profile, *common, "--array-profile", profile, "--cnr", 4,
                         "--fade", int(profile == "fast600"))
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        if profile == "fast600":
            test.assertEqual(data["changed"], 0)
        else:
            test.assertGreater(data["antenna"]["B"]["active_blocks"], 0)
            test.assertGreater(data["matched"], 0)
    clean, _ = sample("clean", *common)
    test.assertEqual(clean["changed"], 0)

# SPDX-License-Identifier: AGPL-3.0-or-later
def verify(test, sample, result, fields):
    for scene in ("spatial", "collinear"):
        data, _ = sample(scene, "--mhz", 20, "--preset", "clean", "--seed", 1337,
                         "--array-profile", scene, "--cnr", 10, "--interference", .95,
                         "--strength", 1, "--warmup", 10, "--fields", 12)
        test.assertEqual(data["matched"], 12)
        test.assertEqual(data["delta"]["buffer_mean_us"], 0)
        if scene == "spatial":
            test.assertLess(data["B"]["paired"]["large"], data["A"]["paired"]["large"])
        else:
            test.assertEqual(data["changed"], 0)

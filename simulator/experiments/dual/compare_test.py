# SPDX-License-Identifier: AGPL-3.0-or-later
"""Small archived replays for the three-way comparison."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import compare
from rescue_report_test import fixture, pair_prefix

bench = compare.bench


def sweep(root, trials, levels, *, scene="steady", seed=42, jobs=2, override=None):
    """Each level supplies stock, rescue and dual strings. See rescue_report_test.fixture."""
    plan = dict(scenes={scene: bench.SCENES[scene]}, standards=["NTSC"], widths=[10], seeds=[seed],
                cnr=list(levels), nominal=False, trials=trials, strength=1, keep_fields=True,
                fields=len(next(iter(levels.values()))[0]), warmup=2, jobs=jobs, target=.9,
                reference="pulse-registered-v1", receiver=bench.PIN, cp_sha256=bench.CP_DIGEST)
    root.mkdir(exist_ok=True)
    (root/"plan.json").write_text(json.dumps(plan))
    pairs, records = [], []
    for db, (stock, rescue, dual) in levels.items():
        for trial in trials:
            pair, rows = fixture(stock, rescue if trial == "rescue" else dual)
            pair.update(scene=scene, trial=trial, seed=seed, cnr=db, blocks=8, includes_phase=1,
                        soft_fm=0, sync_enabled=0, rows_enabled=0, Amean_us=30, Ap99_us=38, Amax_us=87, row_delta_us=.1,
                        Bmean_us=50 if trial == "rescue" else 45, Bp99_us=58, Bmax_us=136)
            pair["extra_us"] = pair["Bmean_us"] - pair["Amean_us"]
            if override:
                override(pair, rows)
            pairs.append(pair)
            records.extend(dict(pair_prefix(pair), **row) for row in rows)
    with (root/"pairs.csv").open("w", newline="") as f:
        bench.write_rows(f, pairs)
    with gzip.open(root/"fields.csv.gz", "wt", newline="") as f:
        bench.write_rows(f, records)


class Comparison(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.left, self.right = [Path(temp.name)/name for name in ("old", "new")]
        self.levels = {-1: ("00310", "11200", "01210"), 0: ("22111", "11111", "11112")}

    def both(self, **options):
        sweep(self.left, ["rescue"], self.levels, **options)
        sweep(self.right, ["dual"], self.levels, **options)
        return [(self.left, self.right)]

    def test_aggregate_and_individual_losses(self):
        result = compare.compare(self.both(scene="handoff"))
        row, = result["summary"]
        self.assertEqual((row["stock_missed"], row["rescue_missed"], row["dual_missed"]), (4, 2, 2))
        self.assertEqual((row["stock_events"], row["rescue_events"], row["dual_events"]), (2, 1, 2))
        self.assertEqual((row["dual_new_failures"], row["lost_vs_rescue"]), (0, 1))
        self.assertEqual((row["dual_detail_lost"], row["detail_lost_vs_rescue"]), (1, 2))
        self.assertEqual([r["interval"] for r in result["regressions"]], ["1", "5"])
        self.assertEqual((row["dual_fast_fields"], row["dual_different"]), (0, 5))
        self.assertFalse(result["timing"])

    def test_joint_and_independent_sweeps(self):
        levels = {-3: ("00", "00", "00"), -2: ("00", "11", "22"), 0: ("11", "11", "11")}
        for seed, root in enumerate((self.left, self.right), 1):
            sweep(root, ["rescue", "dual"], levels, seed=seed)
        pairs = [(self.left, self.left), (self.right, self.right)]
        result = compare.compare(pairs)
        usable, detail = result["crossings"]
        self.assertEqual((usable["seeds"], usable["dual_gain_db"], detail["dual_gain_db"]), (2, 2, 0))
        self.assertEqual(result["summary"][0]["dual_events"], 2)
        with self.assertRaisesRegex(ValueError, "Duplicate replay"):
            compare.compare(pairs * 2)

    def test_reference_and_sampling_guards(self):
        pairs = self.both()
        other = self.levels.copy()
        other[0] = ("22112", "11111", "11112")
        sweep(self.right, ["dual"], other)
        with self.assertRaisesRegex(ValueError, "Changed #49"):
            compare.compare(pairs)
        sweep(self.right, ["dual"], self.levels, seed=99)
        with self.assertRaisesRegex(ValueError, "seeds"):
            compare.compare(pairs)
        for key, value, message in (("baseline", "bad", "Baseline mismatch"), ("Bhold", .01, "hold"),
                                    ("includes_phase", 0, "timing")):
            sweep(self.right, ["dual"], self.levels, override=lambda p, _: p.update({key: value}))
            with self.assertRaisesRegex(ValueError, message):
                compare.compare(pairs)

    def test_subset_requires_explicit_choice_and_exact_matches(self):
        pairs = self.both()
        sweep(self.right, ["dual"], {0: self.levels[0]})
        with self.assertRaisesRegex(ValueError, "cnr"):
            compare.compare(pairs)
        selected = compare.compare(pairs, subset=True)
        self.assertEqual(selected["summary"][0]["fields"], 5)
        self.assertFalse(selected["crossings"])
        sweep(self.right, ["dual"], {8: self.levels[0]})
        with self.assertRaisesRegex(ValueError, "cnr"):
            compare.compare(pairs, subset=True)

    def test_serial_and_cli_fast_parity(self):
        self.levels = {0: ("110", "110", "110")}
        pairs = self.both(jobs=1, scene="fast600")
        result = compare.compare(pairs)
        self.assertEqual(result["timing"][0]["extra_saved_us"], 5)
        cmd = [sys.executable, "-B", compare.__file__, "--pair", *pairs[0], "--require-parity", "--out"]
        subprocess.run([*cmd, self.left/"ok"], capture_output=True, check=True)
        self.assertTrue((self.left/"ok/timing.csv").is_file())
        # Different observation at an invalid interval leaves aggregate scores unchanged.
        sweep(self.right, ["dual"], self.levels, jobs=1, scene="fast600",
              override=lambda p, rows: rows[-1].update(y_mae="33"))
        fail = subprocess.run([*cmd, self.left/"bad"], capture_output=True)
        self.assertEqual(fail.returncode, 1)
        self.assertIn(b"1 differences", fail.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)

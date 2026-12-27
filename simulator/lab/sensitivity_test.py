# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check thresholds, unusable intervals, receiver provenance and reports."""
import csv
import gzip
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sensitivity as bench
import sensitivity_report as report


class Sensitivity(unittest.TestCase):
    def test_crossing(self):
        self.assertEqual(bench.crossing([(3, .9), (2, .89), (1, .95)], .90), "3")
        self.assertEqual(bench.crossing([(-1, 1), (3, .9)], .90), "<=-1")
        self.assertEqual(bench.crossing([(3, .4), (1, .95)], .90), ">3")
        self.assertEqual(report.crossing([(3, .9), (2, .89), (1, .95)]), "3")

    def test_outages_count(self):
        record = dict(valid="1", y_mae="4", wire_pct="75", osd_pct="90")
        lost = dict(record, valid="0", y_mae="")
        self.assertEqual(bench.rates([lost, lost, record, dict(record, wire_pct="74"), lost]), (2, 1, 2))
        self.assertEqual(bench.rates([lost]), (0, 0, 1))

    def test_published_evidence(self):
        root = Path(__file__).parent / "evidence"
        sizes = dict(sweep=720, motion=72, routes=16, holdout=96, methods=896, tracking=144)
        baselines = {}
        for name, count in sizes.items():
            path = root / (name + ".csv")
            with path.open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), count)
            self.assertNotIn("__DATA__", report.render(path))
            for row in rows:
                for arm in "AB":
                    self.assertEqual(float(row[arm + "hold"]), 0)
                if name == "methods":
                    key = tuple(row[k] for k in ("scene", "standard", "mhz", "seed", "cnr"))
                    trials = baselines.setdefault(key, {})
                    self.assertNotIn(row["trial"], trials)
                    trials[row["trial"]] = row["baseline"]
                if row["trial"] != "fusion":
                    continue
                for field in ("valid", "usable", "detail", "return", "outage", "slip"):
                    self.assertEqual(row["A"+field], row["B"+field], (field, row))
                if (row["scene"] in bench.FAST or row["scene"].startswith("flight-")
                        or row["standard"] == "PAL"):
                    self.assertEqual((row["changed"], row["active"]), ("0", "0"))
        self.assertEqual(len(baselines), 112)
        for trials in baselines.values():
            self.assertEqual(len(trials), 8)
            self.assertEqual(len(set(trials.values())), 1)

    def test_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "results"
            subprocess.run([sys.executable, bench.__file__, "--trials", "fusion", "--scenes",
                            "fast", "flight-race", "--strength", "0", "--fields", "4", "--warmup", "7",
                            "--cnr", "6", "18", "--standards", "NTSC", "--widths", "20", "--jobs", "2",
                            "--out", root, "--require-parity", "--keep-fields"], check=True)
            with (root / "pairs.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            for r in rows:
                self.assertEqual(r["Avalid"], r["Bvalid"])
                self.assertEqual(r["changed"], "0")
                self.assertEqual(r["includes_phase"], "1")
                self.assertEqual(float(r["Bhold"]), 0)
            self.assertGreater(sum(int(r["matched"]) for r in rows), 0)
            with gzip.open(root / "fields.csv.gz", "rt") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 32)
            self.assertEqual(len(report.prepare(rows)), 2)
            html = report.render(root / "pairs.csv")
            self.assertIn("flight-race", html)
            self.assertNotIn("__DATA__", html)
            with self.assertRaises(ValueError):
                report.prepare(rows+rows)
            for r in bench.thresholds(rows, .9):
                self.assertEqual(r["A"], r["B"])
                self.assertIn(r["gain_db"], ("", 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)

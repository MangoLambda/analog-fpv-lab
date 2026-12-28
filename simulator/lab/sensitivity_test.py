# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check thresholds, unusable intervals, receiver provenance and reports."""
import csv
import gzip
import json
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

    def test_same_totals_can_hide_a_lock_slip(self):
        a = dict(path="A", latency_us="1", valid="1")
        b = dict(path="B", latency_us="2", valid="1")
        self.assertTrue(bench.identical_intervals([a, b]))
        self.assertFalse(bench.identical_intervals([a, dict(b, valid="0"), dict(a, valid="0"), b]))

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

    def test_dual_overlay(self):
        root = Path(__file__).parent / "evidence"
        dual, rescue = root / "dual.csv", root / "rescue.csv"
        page = report.render(dual, rescue)
        self.assertIn('"peer":', page)
        self.assertNotIn("__DATA__", page)
        with dual.open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 672)
        for row in rows:
            self.assertEqual(row["trial"], "dual")
            self.assertEqual(row["reference"], "pulse-registered-v1")
            self.assertEqual(float(row["Bhold"]), 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.csv"
            for key in ("baseline", "Ausable", "reference", "seed"):
                with path.open("w", newline="") as f:
                    w = csv.DictWriter(f, list(rows[0]))
                    w.writeheader()
                    w.writerow(dict(rows[0], **{key: "different"}))
                    w.writerows(rows[1:])
                with self.assertRaisesRegex(ValueError, "Mismatched"):
                    report.render(path, rescue)

    def test_joint_evidence(self):
        sizes = {"nominal": 288,"holdout": 112,"ablation": 96,"fade": 240,"cnr": 168,"routes": 16,"timing": 20}
        counts = {}
        for name, n in sizes.items():
            path = Path(__file__).parent / "evidence" / f"joint-{name}.csv"
            with path.open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), n)
            self.assertNotIn("__DATA__", report.render(path))
            for r in rows:
                self.assertEqual(float(r["Ahold"]), 0)
                self.assertEqual(float(r["Bhold"]), 0)
                if name == "nominal":
                    mode = r["standard"], r["mhz"]
                    counts[mode] = counts.get(mode, 0) + int(r["joint"])
                if r["scene"] in bench.FAST:
                    self.assertEqual((r["active"], r["changed"]), ("0", "0"))
                    for k in ("valid", "usable", "detail", "slip", "return", "outage"):
                        self.assertEqual(r["A"+k], r["B"+k])
                if name == "ablation" and r["trial"].startswith("without-"):
                    self.assertEqual(r[r["trial"].split("-")[1]], "0")
                    self.assertEqual(r["joint"], "0")
        self.assertEqual(len(counts), 4)
        self.assertTrue(all(value > 0 for value in counts.values()))

    def test_array_metrics(self):
        """Drive known masks through the native meter, including bypass and a partial gap."""
        with tempfile.TemporaryDirectory() as tmp:
            trial = Path(tmp) / "counter"
            trial.mkdir()
            (trial / "experiment.json").write_text(json.dumps(dict(
                id="counter", name="Counter", description="Meter test", stage="antenna",
                methods=["antenna"], sources=["counter.c"])))
            cp = bench.run.ROOT / "mod/hook/cp_mrc4.h"
            (trial / "experiment.h").write_text(f'#include <stdint.h>\n#include "{cp}"\n' + """
#define LAB_ARRAY_METRICS 1
uint32_t array_metrics(void);
void array_reset(int, int);
int array_process(const cp_mrc4_t *, const uint32_t *, int, int, int, int, uint8_t *, float);
""")
            (trial / "counter.c").write_text("""
#include "experiment.h"
static uint32_t piece, mask;
void array_reset(int pal, int mhz) { piece = 0; }
int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc, int up,
                  uint8_t *mixed, float strength) {
    static const uint32_t cycle[] = {15, 3, 5, 5, 9, 9, 9, 17};
    mask = cycle[piece++ % 8];
    return mask != 17;
}
uint32_t array_metrics(void) { return mask; }
""")
            binary = Path(tmp) / "test"
            bench.run.build(binary, trial, "antenna")
            # Two NTSC intervals contain 256 pieces. A gap of 7 pieces + 1
            # sample must suppress exactly eight calls, including the partial.
            for gain, gap, cycles in ((1, [], 32), (0, [], 0), (1, ["--gap", "2", "14113"], 31)):
                args = bench.run.parser().parse_args([
                    "--trial", str(trial), "--preset", "clean", "--warmup", "3",
                    "--fields", "2", "--strength", str(gain), *gap])
                row, _ = bench.trial_result(binary, args, "steady")
                self.assertEqual(row["blocks"], 256)
                for k, count in dict(estimated=8, active=7, joint=1, veto=1, fs=2, mvdr=3, mmse=4).items():
                    self.assertEqual(row[k], cycles * count, k)
                for arm in "AB":
                    self.assertGreaterEqual(row[arm+"max_us"], row[arm+"p99_us"])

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
                self.assertNotIn("joint", r)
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

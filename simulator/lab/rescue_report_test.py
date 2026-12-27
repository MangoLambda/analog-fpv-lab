# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline fixtures for paired outage and sensitivity reporting."""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import rescue_report as report
import sensitivity as bench


def fixture(a="11001", b="11001"):
    """0 = invalid, 1 = detailed, 2 = usable only, 3 = valid but unusable."""
    pair = dict(scene="fast", standard="NTSC", mhz="10", seed="42", cnr="4.0", trial="rescue",
                fields=len(a), warmup=2, strength=1, changed=0, active=0, Ahold=0, Bhold=0)
    rows = []
    for i, sample in enumerate(zip(a, b), 1):
        for side, value in zip("AB", sample):
            rows.append(dict(interval=str(i), path=side, samples=str(i*256256), clean_ok="1",
                             changed_y="0", changed_uv="0", latency_us="1" if side == "A" else "4",
                             valid=str(int(value != "0")), y_mae=["", "4", "10", "25"][int(value)],
                             wire_pct="75", osd_pct="90"))
    for i, side in enumerate("AB"):
        path = rows[i::2]
        pair[side+"valid"] = sum(int(x["valid"]) for x in path)
        pair[side+"usable"], pair[side+"detail"], pair[side+"outage"] = bench.rates(path)
    identity = [[r[k] for k in ("interval", "path", "samples", "clean_ok", "valid", "y_mae", "wire_pct", "osd_pct")]
                for r in rows[::2]]
    pair["baseline"] = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24]
    return pair, rows


def archive(root, pair, rows):
    plan = dict(scenes={"fast": []}, standards=["NTSC"], widths=[10], seeds=[42], cnr=[4], nominal=False,
                trials=["rescue"], strength=1, keep_fields=True, fields=5, warmup=2,
                receiver=bench.PIN, cp_sha256=bench.CP_DIGEST)
    (root / "plan.json").write_text(json.dumps(plan))
    with (root / "pairs.csv").open("w", newline="") as f:
        bench.write_rows(f, [pair])
    with gzip.open(root / "fields.csv.gz", "wt", newline="") as f:
        bench.write_rows(f, [dict(pair_prefix(pair), **r) for r in rows])


def pair_prefix(pair):
    return {k: pair[k] for k in ("scene", "standard", "mhz", "seed", "cnr", "trial")}


class Report(unittest.TestCase):
    def test_paired_misses_and_replay_boundaries(self):
        result = report.evaluate(*fixture("00310", "10200"))
        self.assertEqual((result["Amissed"], result["Bmissed"]), (4, 3))
        self.assertEqual((result["Alongest"], result["Blongest"]), (3, 2))
        self.assertEqual((result["rescued"], result["new_failures"]), (2, 1))
        self.assertEqual((result["detail_gained"], result["detail_lost"]), (1, 1))
        pooled = report.pool([result, result])
        self.assertEqual((pooled["Aevents"], pooled["Alongest"]), (4, 3))
        self.assertEqual((pooled["missed_reduction_pct"], pooled["events_reduction_pct"]), (25, 0))
        self.assertEqual(report.reduction(0, 1), "")

    def test_exact_fading_even_when_counts_match(self):
        pair, rows = fixture()
        self.assertEqual(report.evaluate(pair, rows)["fast_differences"], 0)
        rows[5]["y_mae"] = "35"  # A difference on an invalid interval.
        rows[0]["changed_uv"] = rows[1]["changed_uv"] = "3"
        pair["changed"] = 1
        self.assertEqual(report.evaluate(pair, rows)["fast_differences"], 2)
        with self.assertRaisesRegex(ValueError, "row hold"):
            report.evaluate(dict(pair, Bhold="0.1"), rows)
        with self.assertRaisesRegex(ValueError, "disagree"):
            report.evaluate(dict(pair, Avalid=5), rows)

    def test_reference_and_bypass_guards(self):
        pair, fields = fixture()
        with self.assertRaisesRegex(ValueError, "guard activated"):
            report.evaluate(dict(pair, rows_enabled=1), fields)
        with tempfile.TemporaryDirectory() as tmp:
            roots = [Path(tmp) / label for label in ("stock", "registered")]
            for root in roots:
                root.mkdir()
                (root / "plan.json").write_text(json.dumps(dict(reference=root.name)))
            with self.assertRaisesRegex(ValueError, "separately"):
                report.report(roots, "rescue")

    def test_pool_requires_disjoint_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            roots = [Path(tmp) / label for label in ("one", "two")]
            for root in roots:
                root.mkdir()
                archive(root, *fixture())
            with self.assertRaisesRegex(ValueError, "disjoint seeds"):
                report.report(roots, "rescue", "fast")
            pair, rows = fixture()
            pair["seed"] = "43"
            archive(roots[1], pair, rows)
            plan = roots[1] / "plan.json"
            plan.write_text(json.dumps(dict(json.loads(plan.read_text()), seeds=[43])))
            _, points, _ = report.report(roots, "rescue", "fast")
            self.assertEqual((points[0]["runs"], points[0]["fields"]), (2, 10))

    def test_censored_and_ambiguous_crossings(self):
        def limits(a, b):
            return report.crossing([dict(cnr=i, fields=10, Amissed=x, Bmissed=y)
                                    for i, (x, y) in enumerate(zip(a, b))], "usable")
        censored = limits([2, 2], [1, 0])
        self.assertEqual((censored["A"], censored["B"], censored["gain_db"]), (">1", "<=0", ""))
        reversed_grid = limits([1, 2, 1], [2, 1, 1])
        self.assertEqual((reversed_grid["A"], reversed_grid["A_reversal"], reversed_grid["gain_db"]),
                         ("2", 1, ""))
        gain = limits([4, 3, 3, 2, 1], [2, 1, 1, 1, 1])
        self.assertEqual((gain["gain_db"], gain["gain_low_db"], gain["gain_high_db"]), (3, 2, 4))

    def test_complete_archives_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pair, rows = fixture()
            archive(root, pair, rows)
            cmd = [sys.executable, report.__file__, str(root), "--require-parity", "--out"]
            subprocess.run([*cmd, root / "ok"], check=True, capture_output=True)
            self.assertIn("5 intervals with 0 differences", (root / "ok/README.md").read_text(encoding="utf8"))
            archive(root, dict(pair, active=1), rows)
            fail = subprocess.run([*cmd, root / "diverged"], capture_output=True)
            self.assertEqual(fail.returncode, 1)
            self.assertIn(b"divergence", fail.stderr)
            archive(root, pair, rows + rows[:2])
            with self.assertRaisesRegex(ValueError, "archive tail"):
                report.report([root], "rescue")
            archive(root, dict(pair, baseline="0"), rows)
            with self.assertRaisesRegex(ValueError, "Baseline mismatch"):
                report.report([root], "rescue")


if __name__ == "__main__":
    unittest.main(verbosity=2)

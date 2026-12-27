# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run python3 simulator/lab/antenna_test.py from the repository root."""
import contextlib
import io
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import run


TRIAL = run.ROOT / "simulator/experiments/covmrc"


class AntennaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.root = Path(work.name)
        cls.raw = cls.root / "raw.iqp"
        cls.base = cls.root / "base"
        cls.trial = cls.root / "antenna"
        check = cls.root / "profiles"
        sources = [TRIAL / name for name in run.experiments.manifest(TRIAL)["sources"]]
        subprocess.run(
            [run.compiler(), *run.FLAGS, "-DLAB_ANTENNA=1", "-I", TRIAL,
             run.HERE / "rf/profiles_test.c", run.HERE / "replay/replay.c",
             run.ROOT / "simulator/channel.c", run.ROOT / "mod/view/iqlp.c",
             *sources, "-lm", "-o", check],
            check=True,
        )
        subprocess.run([check, cls.raw], env=dict(os.environ, LAB_ARRAY_PROFILE="standard"),
                       timeout=40, check=True)
        run.build(cls.base)
        run.build(cls.trial, TRIAL, "antenna")

    def case(self, label, *args, ordinary=False):
        out = self.root / label
        opts = run.parser().parse_args(["--out", str(out), "--strength", "0", *map(str, args)])
        if not ordinary:
            opts.trial = TRIAL
        with contextlib.redirect_stdout(io.StringIO()):
            result = run.run(opts, self.base if ordinary else self.trial)
        self.assertEqual(result["A"], result["B"])
        self.assertEqual(result["changed"], 0)
        self.assertGreater(result["matched"], 0, "blank output is not evidence of parity")
        if not ordinary:
            for path in "AB":
                self.assertEqual(result["antenna"][path]["active_blocks"], 0)
        # Compare every interval. Ignore only host execution timing.
        fields = run.records(out / "fields.csv")
        for item in fields:
            item.pop("latency_us")
        return result, fields

    def test_synthetic_matches_ordinary(self):
        for tag, args, lost in (
            ("clean", ["--mhz", 20], 0),
            ("gap", ["--pal", "--mhz", 10, "--cnr", 14, "--array-profile", "spatial",
                     "--interference", 0.7, "--gap", 2, 15360], 15360),
        ):
            with self.subTest(case=tag):
                opts = ["--seed", 2028, "--fields", 4, "--warmup", 6, "--preset", "clean", *args]
                _, expected = self.case("ordinary-" + tag, *opts, ordinary=True)
                result, actual = self.case("trial-" + tag, *opts)
                self.assertEqual(actual, expected)
                for path in "AB":
                    self.assertEqual(result["timing"][path]["lost_samples"], lost)

    def test_flight(self):
        exe = self.root / "flight"
        subprocess.run([run.compiler(), *run.FLAGS, run.HERE / "rf/flight_test.c",
                        run.ROOT / "simulator/channel.c", run.ROOT / "mod/view/iqlp.c",
                        "-lm", "-o", exe], check=True)
        subprocess.run([exe], check=True, timeout=90)

    def test_raw_replay(self):
        for mhz in (10, 20):
            with self.subTest(mhz=mhz):
                result, fields = self.case(f"raw-{mhz}", "--capture", self.raw, "--mhz", mhz)
                self.assertEqual(result["intervals"], 7)
                self.assertEqual(result["A"]["with_reference"], 0)
                for path in "AB":
                    self.assertEqual(result["timing"][path]["lost_samples"], 15360)
                    self.assertEqual(result["antenna"][path]["samples"], 7 * 256256 - 15360)
                    gaps = [r for r in fields if r["path"] == path and int(r["lost"])]
                    self.assertEqual([(r["interval"], r["valid"]) for r in gaps], [("4", "0")])

    def test_refuse_combined_or_mixed_capture(self):
        wrong = self.root / "wrong.iqp"
        header = struct.Struct("<4sHBBHHI")
        combined = header.pack(b"IQP1", 2, 5, 0, 1, 0, 0) + bytes(16 + 2)
        wrong.write_bytes(combined)
        opts = run.parser().parse_args(["--trial", str(TRIAL), "--capture", str(wrong)])
        with self.assertRaisesRegex(ValueError, "IQ8X4"):
            run.configure(opts)
        # Pass the initial format check, then switch to combined samples.
        # The native preflight must reject the file before emitting output.
        wrong.write_bytes(header.pack(b"IQP1", 1, 4, 0, 1, 0, 0) + bytes(8) + combined)
        plan, _ = run.configure(opts)
        result = subprocess.run([self.trial, wrong], input=plan, capture_output=True,
                                timeout=10, cwd=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"IQ8X4", result.stderr)
        self.assertFalse((self.root / "fields.csv").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)

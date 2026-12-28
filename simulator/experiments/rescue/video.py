# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cross-check synthetic RF with the bundled Acadia clip as video input."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import itertools
import os
from pathlib import Path
import subprocess
import tempfile
from sweep import HERE, bench, run, reference_flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--trial", type=Path, default=HERE)
    opt = parser.parse_args()
    opt.trial = opt.trial.resolve()
    opt.strength, opt.fields, opt.warmup = 1., 16, 12
    scenes = "steady mixed fast fast600 moving onset flight-race flight-urban".split()
    cases = itertools.product(scenes, ("NTSC", "PAL"), (10, 20), (77467, 90401))

    def config(case):
        cnr = {"steady": -1, "mixed": 0}.get(case[0])
        a = bench.arguments((*case, cnr), opt, opt.trial)
        a.video = run.ROOT / "simulator/acadia.mp4"
        return a

    clips = {}
    for standard, height in (("NTSC", 240), ("PAL", 288)):
        frames = io.BytesIO()
        run.feed(config(("mixed", standard, 10, 1337)), frames)
        clips[standard] = frames.getvalue()
        if len(clips[standard]) != 640 * height * 4 * opt.fields:
            raise ValueError("Incomplete source")

    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "receiver"
        run.FLAGS.extend(reference_flags())
        run.build(exe, opt.trial, "antenna")

        def work(case):
            scene, standard, mhz, seed = case
            plan, cfg = run.configure(config(case))
            with tempfile.TemporaryDirectory() as cwd:
                subprocess.run([exe, "-"], cwd=cwd, input=plan + clips[standard], check=True,
                               env=dict(os.environ, LAB_ARRAY_PROFILE=cfg["array_profile"]))
                result = run.summarize(Path(cwd), cfg)
                fields = run.records(Path(cwd) / "fields.csv")
            meter = result["antenna"]["B"]
            r = dict(scene=scene, standard=standard, mhz=mhz, seed=seed, cnr=cfg["cnr"],
                     fields=result["intervals"], matched=result["matched"], changed=result["changed"],
                     active=meter["active_blocks"], blocks=meter["blocks"], **result["array_metrics"])
            r["same"] = int(bench.identical_intervals(fields))
            for index, side in enumerate("AB"):
                r[side+"usable"] = bench.rates(fields[index::2])[0]
                r[side+"valid"] = result[side]["valid"]
                r[side+"hold"] = result["timing"][side]["buffer_max_us"]
                for name in ("large", "y_mae", "uv_mae", "motion_mae", "edge_pct", "temporal_mae"):
                    r[side+name] = result[side]["paired"][name]
            if r["Ahold"] or r["Bhold"] or r["fields"] != opt.fields:
                raise ValueError(f"Buffering or missing data at {case}")
            if scene in bench.FAST and (not r["same"] or r["changed"] or r["active"] or r["sync_enabled"]):
                raise ValueError(f"Diverged from #49 at {case}")
            return r

        with ThreadPoolExecutor(opt.jobs) as pool, opt.out.open("x", newline="") as stream:
            bench.write_rows(stream, pool.map(work, cases))


if __name__ == "__main__":
    main()

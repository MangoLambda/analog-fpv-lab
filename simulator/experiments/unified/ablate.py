# SPDX-License-Identifier: AGPL-3.0-or-later
"""Replay a fixed IQ plan with each adaptive correction omitted in turn."""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lab"))
import sensitivity as bench

MASK = {"unified": 14, "without-fs": 12, "without-mvdr": 10, "without-mmse": 6}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seeds", nargs="+", type=int, default=[7101, 7102, 7103, 7104])
    p.add_argument("--scenes", nargs="+", choices=bench.SCENES, default=["mixed", "burst", "echo"])
    p.add_argument("--warmup", type=int, default=10)
    p.add_argument("--fields", type=int, default=16)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--keep-fields", action="store_true")
    opt = p.parse_args()
    if opt.jobs < 1 or any(len(x) != len(set(x)) for x in (opt.seeds, opt.scenes)):
        p.error("Choose a positive worker count and unique seeds and scenes")
    source = (bench.run.ROOT / "mod/hook/cp_mrc4.h").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(source).hexdigest() != bench.CP_DIGEST:
        p.error("Restore the pinned #49 combiner")
    opt.trials = list(MASK)
    opt.standards, opt.widths = ["NTSC", "PAL"], [10, 20]
    opt.cnr, opt.strength, opt.require_parity = [None], 1., False
    root = opt.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    plan = {k: v for k, v in vars(opt).items() if k != "out"}
    plan.update(masks=MASK, receiver=bench.PIN, scenes={k: bench.SCENES[k] for k in opt.scenes})
    (root/"plan.json").write_text(json.dumps(plan, indent=2)+"\n", encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        # Each build uses the same native receiver and guard. Only the
        # correction mask differs. No alternative runs inside the receiver.
        variants = {"unified": HERE}
        for name, mask in MASK.items():
            if name == "unified":
                continue
            folder = Path(tmp) / name
            folder.mkdir()
            spec = bench.run.experiments.manifest(HERE)
            spec.update(id=name, name=name, sources=["variant.c"])
            (folder/"experiment.json").write_text(json.dumps(spec))
            (folder/"experiment.h").write_text(f'#include "{HERE}/experiment.h"\n')
            (folder/"variant.c").write_text(f'#define UNIFIED_MASK {mask}\n#include "{HERE}/unified.c"\n')
            variants[name] = folder
        bench.run_sweep(opt, variants, root)


if __name__ == "__main__":
    main()

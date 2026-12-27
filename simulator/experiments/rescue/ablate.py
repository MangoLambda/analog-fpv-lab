# SPDX-License-Identifier: AGPL-3.0-or-later
"""Remove one stage at a time, keeping the inputs and clean clock fixed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
from pathlib import Path
import tempfile
from sweep import HERE, bench, run, reference_flags

LABELS = ["full", "without-arm-vote", "without-soft-fm", "without-rows", "without-sync"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=6)
    opt = p.parse_args()
    opt.warmup, opt.fields, opt.strength = 12, 16, 1.
    cp = (run.ROOT / "mod/hook/cp_mrc4.h").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(cp).hexdigest() != bench.CP_DIGEST:
        p.error("Restore the #49 combiner")
    archive = run.HERE / "evidence" / "rescue.csv"
    metrics = ("baseline", "Ausable", "Busable", "Adetail", "Bdetail", "Avalid", "Bvalid",
               "By_mae", "Blarge", "Bslip", "active", "soft_fm")
    keys = ("scene", "standard", "mhz", "seed", "cnr")
    frozen = {tuple(row[k] for k in keys): row for row in run.records(archive)}
    cases = list(itertools.product(["steady", "mixed"], ["NTSC", "PAL"], [10, 20],
                                   [92357, 48131], [-2, 0, 2]))
    with tempfile.TemporaryDirectory() as tmp:
        flags = run.FLAGS + reference_flags()
        for i, variant in enumerate(LABELS):
            run.FLAGS = flags + [f"-DRESCUE_OMIT={i}"]
            run.build(Path(tmp) / variant, HERE, "antenna")

        def compare(case):
            opts = bench.arguments(case, opt, HERE)
            group = []
            for variant in LABELS:
                row, _ = bench.trial_result(Path(tmp) / variant, opts, case[0])
                ref = frozen[tuple(str(row[k]) for k in keys)]
                for k in (metrics if variant == "full" else ("baseline",)):
                    if str(row[k] if row[k] is not None else "") != ref[k]:
                        raise ValueError(f"{variant} replay changed {k} at {case}")
                group.append(dict(variant=variant, **{k: row[k] for k in (*keys, "fields", *metrics)}))
            return group

        with ThreadPoolExecutor(opt.jobs) as pool, opt.out.open("x", newline="") as f:
            bench.write_rows(f, itertools.chain.from_iterable(pool.map(compare, cases)))


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paired four-arm receiver benchmark. Run from the Analog Lab root."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import tempfile

import run

# Fixed before comparison. Vary carrier/noise independently of burst power.
# Name: profile, nominal CNR, echo voltage, burst voltage, fade depth, other options.
CASES = {
    "clean": ("standard", 60, 0, 0, 0),
    "unequal": ("unequal", 5, 0, 0, 0),
    "weak": ("standard", 5, 0.12, 0, .12),
    "fast": ("fast", 12, 0, 0, 1),
    "fast600": ("fast600", 12, 0, 0, 1),
    "weak600": ("fast600", 6, 0, 0, 1),
    "rapid_echo": ("fast600", 20, .6, 0, 1),
    "fade_echo": ("fast", 20, .6, 0, 1),
    "echo": ("echoes", 16, .75, 0, .15),
    "short": ("standard", 20, .60, 0, 0),
    "burst": ("spatial", 10, 0, .95, 0),
    "near": ("spatial", 6, .12, .75, .12),
    "moving": ("spatial-fast", 12, .12, .8, 1),
    "control": ("collinear", 10, 0, .95, 0),
    "gap": ("spatial", 10, 0, .95, 0, "--gap", 4, 15360),
    "onset": ("spatial-fast", 12, .12, .8, 1, "--acquire-clean"),
}


def setup(case, mhz, seed, standard, fields, warmup, strength):
    profile, cnr, echo, jammer, fade, *extra = CASES[case]
    args = ["--preset", "clean", "--array-profile", profile, "--cnr", cnr, "--echo", echo,
            "--interference", jammer, "--fade", fade, "--seed", seed, "--mhz", mhz,
            "--fields", fields, "--warmup", warmup, "--strength", strength, *extra]
    if standard == "PAL":
        args.append("--pal")
    return list(map(str, args))


def score(root, trial, label, name, binary, args):
    out = root / label / name
    plan = run.parser().parse_args([*args, "--out", str(out), "--trial", str(trial)])
    result = run.run(plan, binary)
    meter = result["antenna"]
    row = dict(trial=name, matched=result["matched"], changed=result["changed"],
               active=meter["B"]["active_blocks"], blocks=meter["B"]["blocks"])
    for k in "AB":
        data = result[k]
        row[k+"valid"] = data["valid"]
        row[k+"usable"] = data["usable"]
        for key in ("y_mae", "uv_mae", "large", "osd_pct", "wire_pct"):
            value = data["paired"][key]
            row[k+key] = None if value is None else round(value, 5)
        row[k+"mean_us"] = round(meter[k]["mean_us"], 3)
        row[k+"p99_us"] = meter[k]["p99_us"]
    for key in ("buffer_mean_us", "latency_mean_us", "latency_p99_us"):
        value = result["delta"][key]
        row["delta_"+key] = None if value is None else round(value, 4)
    if result["antenna"]["A"]["active_blocks"]:
        raise RuntimeError("An experiment ran on the reference receiver")
    row["includes_phase"] = int(meter["includes_phase"])
    row["extra_us"] = round(meter["delta"]["mean_us"], 3)
    # Verify A follows the exact same path across builds, including lock
    # and the position of field boundaries. Never compare timing as data.
    cols = ("samples", "last_completion", "completed", "valid", "vlock", "hlock", "y_mae", "uv_mae", "large")
    identity = [tuple(r[k] for k in cols) for r in run.records(out / "fields.csv") if r["path"] == "A"]
    return row, identity


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--trials", nargs="+", default=["covmrc", "mvdr", "fsmrc", "adaptive"])
    p.add_argument("--seeds", type=int, nargs="+", default=[1337])
    p.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    p.add_argument("--standards", nargs="+", choices=["NTSC", "PAL"], default=["NTSC", "PAL"])
    p.add_argument("--widths", type=int, nargs="+", choices=[10, 20], default=[10, 20])
    p.add_argument("--fields", type=int, default=12)
    p.add_argument("--warmup", type=int, default=8)
    p.add_argument("--strength", type=float, default=1)
    p.add_argument("--jobs", type=int, default=1, help="Use one job for timing comparisons")
    opt = p.parse_args()
    if opt.jobs < 1:
        p.error("--jobs must be positive")
    for group in ("trials", "seeds", "cases", "standards", "widths"):
        values = getattr(opt, group)
        if len(values) != len(set(values)):
            p.error(f"--{group} must contain unique values")
    root = opt.out.resolve()
    try:
        root.mkdir(parents=True)
    except FileExistsError:
        p.error("Choose a new output directory to preserve existing results")
    trials = {t.name: t for t in run.experiments.discover()}
    if not set(opt.trials) <= trials.keys():
        p.error("Unknown trial")
    with tempfile.TemporaryDirectory() as tmp:
        binaries = {}
        for name in opt.trials:
            trial = trials[name]
            if run.select_method(trial, "auto") != "antenna":
                p.error("Only antenna experiments can be compared")
            binaries[name] = Path(tmp) / name
            run.build(binaries[name], trial)

        def execute(params):
            case, bw, seed, standard = params
            label = f"{case}-{standard}-{bw}-{seed}"
            args = setup(*params, opt.fields, opt.warmup, opt.strength)
            group, first = [], None
            for name in opt.trials:
                row, identity = score(root, trials[name], label, name, binaries[name], args)
                if first is not None and first != identity:
                    raise RuntimeError(f"Baseline changed in {label}/{name}")
                first = identity
                group.append(dict(case=case, standard=standard, mhz=bw, seed=seed, fields=opt.fields,
                                  warmup=opt.warmup, strength=opt.strength, **row))
            return group
        queue = [(c, w, s, t) for c in opt.cases for t in opt.standards for w in opt.widths for s in opt.seeds]
        with (root / "matrix.csv").open("x", newline="") as f, ThreadPoolExecutor(opt.jobs) as pool:
            writer = None
            for group in pool.map(execute, queue):
                if writer is None:
                    writer = csv.DictWriter(f, list(group[0]), lineterminator="\n")
                    writer.writeheader()
                writer.writerows(group)
                f.flush()


if __name__ == "__main__":
    main()

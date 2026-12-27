# SPDX-License-Identifier: AGPL-3.0-or-later
"""Native paired CNR sweeps. No recordings or hardware required."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

import run

PIN = "21d409b96debd3a47efc94b003e87c80b5102cd2"
CP_DIGEST = "35597808aa033d739bfbfccec996696e0e05ad14609bb8fdb0260c8e84e797ef"
# Array profile, nominal CNR, echo, fade, interference, optional arguments.
SCENES = {
    "steady": ("standard", 8, 0, 0, 0),
    "unequal": ("unequal", 8, 0, 0, 0),
    "burst": ("spatial", 10, 0, 0, .95),
    "echo": ("standard", 20, .60, 0, 0),
    "mixed": ("spatial", 20, .60, 0, .95),
    "aligned": ("collinear", 14, 0, 0, .95),
    "long": ("echoes", 16, .75, .15, 0),
    "clicks": ("standard", 16, 0, 0, 0, "--hits", 240),
    "fast": ("fast", 12, 0, 1, 0),
    "fast600": ("fast600", 6, 0, 1, 0),
    "moving": ("spatial-fast", 12, .12, 1, .80),
    "onset": ("spatial-fast", 12, .12, 1, .80, "--acquire-clean"),
    "handoff": ("spatial-fast", 12, .12, 1, .80, "--acquire-weak"),
    "gap": ("spatial", 10, 0, 0, .95, "--gap", 4, 15360),
    "return": ("standard", 12, 0, 0, 0, "--drop", 4, 3),
    **{k: (k, *v) for k, v in run.FLIGHTS.items()},
}
FAST = {"fast", "fast600", "moving", "onset"}
DEF_SCENES = ["steady", "unequal", "fast600", *run.FLIGHTS]


def arguments(key, opt, trial):
    scene, standard, width, seed, cnr = key
    profile, nominal, echo, fade, interference, *extra = SCENES[scene]
    args = ["--trial", trial, "--strength", opt.strength, "--preset", "clean", "--array-profile", profile,
            "--cnr", nominal if cnr is None else cnr, "--echo", echo, "--fade", fade,
            "--interference", interference, "--seed", seed, "--mhz", width, "--fields", opt.fields,
            "--warmup", opt.warmup, *extra]
    if standard == "PAL":
        args.append("--pal")
    return run.parser().parse_args(list(map(str, args)))


def rates(fields):
    # Score every interval against the clean clock, including no-output intervals.
    usable = [r["valid"] == "1" and bool(r["y_mae"]) and 0 <= float(r["y_mae"]) < 25 for r in fields]
    detail = [ok and float(r["y_mae"]) < 10 and float(r["wire_pct"]) >= 75 and
              float(r["osd_pct"]) >= 90 for r, ok in zip(fields, usable)]
    longest = max((len(list(g)) for flag, g in itertools.groupby(usable) if not flag), default=0)
    return sum(usable), sum(detail), longest


def identical_intervals(fields):
    """Compare lock, timing in samples and every observation, including invalid fields."""
    if len(fields) % 2:
        return False
    return all(a[k] == b[k] for a, b in zip(fields[::2], fields[1::2])
               for k in a.keys() - {"path", "latency_us"})


def trial_result(binary, config, scene, require_parity=False):
    plan, s = run.configure(config)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run([binary, "-"], input=plan, cwd=root, check=True,
                       env=dict(os.environ, LAB_ARRAY_PROFILE=s["array_profile"]))
        result = run.summarize(root, s)
        fields = run.records(root / "fields.csv")
        raw = (root / "fields.csv").read_bytes()
    if require_parity and scene in FAST and not identical_intervals(fields):
        raise RuntimeError(f"Fast control diverged at {scene}, {s['standard']} {s['mhz']} MHz, "
                           f"seed {s['seed']}, CNR {s['cnr']}, trial {s['trial']}")
    meter = result["antenna"]
    if meter["A"]["active_blocks"] or result["intervals"] != s["fields"]:
        raise RuntimeError("Unexpected baseline activity or truncated run")
    row = dict(scene=scene, standard=s["standard"], mhz=s["mhz"], seed=s["seed"], cnr=s["cnr"],
               fields=s["fields"], warmup=s["warmup"], trial=s["trial"], strength=s["strength"],
               matched=result["matched"], changed=result["changed"], active=meter["B"]["active_blocks"],
               blocks=meter["B"]["blocks"])
    # Exclude host time and pairwise change counts when comparing baseline paths.
    identity = [[v for k, v in r.items() if k not in ("latency_us", "changed_y", "changed_uv")]
                for r in fields[::2]]
    row["baseline"] = hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24]
    for i, side in enumerate("AB"):
        path = fields[i::2]
        usable, detail, loss = rates(path)
        stats = result[side]
        row[side+"valid"] = stats["valid"]
        row[side+"usable"] = usable
        row[side+"detail"] = detail
        row[side+"outage"] = loss
        row[side+"return"] = stats.get("return")
        row[side+"slip"] = sum(r["valid"] == "1" and float(r["phase_lines"]) > .5 for r in path)
        for k in ("large", "y_mae", "uv_mae", "edge_pct", "wire_pct", "osd_pct"):
            row[side+k] = stats["paired"][k]
        for k in ("mean_us", "p99_us"):
            row[side+k] = meter[side][k]
        row[side+"hold"] = result["timing"][side]["buffer_mean_us"]
    row["includes_phase"] = int(meter["includes_phase"])
    row["picture_calls"] = int(result["timing"]["B"]["trial_calls"])
    row["picture_us"] = result["timing"]["B"]["trial_us"]
    row["extra_us"] = meter["delta"]["mean_us"]
    row["row_delta_us"] = result["delta"]["latency_mean_us"]
    if "array_metrics" in result:
        row.update(result["array_metrics"])
        for side in "AB":
            row[side+"max_us"] = meter[side]["max_us"]
    if row["Ahold"] or row["Bhold"]:
        raise RuntimeError("Unexpected row buffering")
    return row, raw


def crossing(points, target):
    """Lowest sampled CNR passing the criterion there and at every higher point."""
    ordered = sorted(points)
    bad = [i for i, (_, rate) in enumerate(ordered) if rate < target]
    if not bad:
        return "<=" + format(ordered[0][0], "g")
    if bad[-1] == len(ordered) - 1:
        return ">" + format(ordered[-1][0], "g")
    return format(ordered[bad[-1]+1][0], "g")


def thresholds(rows, target):
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r["trial"], r["scene"], r["standard"], r["mhz"]][float(r["cnr"])].append(r)
    for (trial, scene, std, width), points in groups.items():
        if len(points) < 2:
            continue
        for metric in ("usable", "detail"):
            out = dict(trial=trial, scene=scene, standard=std, mhz=width, metric=metric, target=target)
            for k in "AB":
                rates_by_cnr = [(db, sum(int(r[k+metric]) for r in runs)/sum(int(r["fields"]) for r in runs))
                                for db, runs in points.items()]
                out[k] = crossing(rates_by_cnr, target)
            out["gain_db"] = "" if any(out[k][0] in "<>" for k in "AB") else round(float(out["A"])-float(out["B"]), 4)
            yield out


def write_rows(f, rows):
    writer = None
    for r in rows:
        if writer is None:
            writer = csv.DictWriter(f, list(r), lineterminator="\n")
            writer.writeheader()
        writer.writerow(r)
        f.flush()


def run_sweep(opt, trials, root):
    cases = list(itertools.product(opt.scenes, opt.standards, opt.widths, opt.seeds, opt.cnr))
    with tempfile.TemporaryDirectory() as tmp:
        binaries = {}
        for name in opt.trials:
            binaries[name] = Path(tmp).resolve() / name
            run.build(binaries[name], trials[name], "antenna")

        def worker(case):
            group = []
            for name in opt.trials:
                a = arguments(case, opt, trials[name])
                row, raw = trial_result(binaries[name], a, case[0], opt.require_parity)
                if group and group[0][0]["baseline"] != row["baseline"]:
                    raise RuntimeError(f"Reference changed for {case}")
                group.append((row, raw))
            return group

        def collect(pool, archive):
            for idx, group in enumerate(pool.map(worker, cases), 1):
                if idx == 1:
                    # Each group has all trials. Include optional columns even
                    # when the first trial does not implement activity metrics.
                    for trial, _ in group[1:]:
                        for key in trial:
                            group[0][0].setdefault(key, None)
                for row, raw in group:
                    if archive:
                        prefix = ",".join(str(row[k]) for k in ("scene", "standard", "mhz", "seed", "cnr", "trial"))
                        header, *records = raw.splitlines()
                        if idx == 1 and row is group[0][0]:
                            archive.write(b"scene,standard,mhz,seed,cnr,trial,"+header+b"\n")
                        archive.writelines(prefix.encode()+b","+line+b"\n" for line in records)
                    yield row
                if idx % 10 == 0 or idx == len(cases):
                    print(f"{idx}/{len(cases)} conditions", flush=True)

        with ThreadPoolExecutor(opt.jobs) as pool, (root/"pairs.csv").open("x", newline="") as f:
            if opt.keep_fields:
                with gzip.open(root/"fields.csv.gz", "wb") as archive:
                    write_rows(f, collect(pool, archive))
            else:
                write_rows(f, collect(pool, None))
    rows = run.records(root/"pairs.csv")
    if len(opt.cnr) > 1:
        with (root/"thresholds.csv").open("x", newline="") as f:
            write_rows(f, thresholds(rows, .9))
    print(f"{len(rows)} paired comparisons in {root}")
    return rows


def main(reference='upstream'):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--trials", nargs="+", default=["fusion"])
    p.add_argument("--scenes", nargs="+", choices=SCENES, default=DEF_SCENES)
    p.add_argument("--standards", nargs="+", choices=["NTSC", "PAL"], default=["NTSC", "PAL"])
    p.add_argument("--widths", nargs="+", type=int, choices=[10, 20], default=[10, 20])
    p.add_argument("--seeds", nargs="+", type=int, default=[1337])
    grid = p.add_mutually_exclusive_group()
    grid.add_argument("--cnr", type=float, nargs="+", default=[0, 4, 6, 8, 10, 12, 16, 20])
    grid.add_argument("--nominal", action="store_true", help="One preset CNR per scene")
    p.add_argument("--fields", type=int, default=16)
    p.add_argument("--warmup", type=int, default=10)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--strength", type=float, default=1)
    p.add_argument("--keep-fields", action="store_true")
    p.add_argument("--require-parity", action="store_true", help="Fail if fast-fade controls diverge")
    opt = p.parse_args()
    if opt.nominal:
        opt.cnr = [None]
    if opt.jobs < 1:
        p.error("Use a positive job count")
    for key in ("scenes", "standards", "widths", "seeds", "trials", "cnr"):
        values = getattr(opt, key)
        if len(set(values)) != len(values):
            p.error(f"Duplicate --{key} value")
    trials = {d.name: d for d in run.experiments.discover()}
    if any(name not in trials or run.select_method(trials[name], "auto") != "antenna" for name in opt.trials):
        p.error("Select a native antenna trial")
    source = (run.ROOT / "mod/hook/cp_mrc4.h").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(source).hexdigest() != CP_DIGEST:
        p.error(f"Baseline differs from #49 at {PIN}. Restore the pinned receiver for this sweep")
    root = opt.out.resolve()
    if root.exists():
        p.error("Choose a new output folder")
    root.mkdir(parents=True)
    plan = {k: v for k, v in vars(opt).items() if k != "out"}
    plan.update(reference=reference, target=.9, receiver=PIN, cp_sha256=CP_DIGEST, scenes={k: SCENES[k] for k in opt.scenes})
    (root / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    rows = run_sweep(opt, trials, root)
    if opt.require_parity:
        fast = [r for r in rows if r["scene"] in FAST]
        if not fast or any(int(r["active"]) or int(r["changed"]) or r["Avalid"] != r["Bvalid"]
                           or int(r.get("sync_enabled") or 0) or int(r.get("rows_enabled") or 0)
                           for r in fast):
            p.exit(1, "Missing fast controls or divergence from upstream. Inspect pairs.csv\n")


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare registered rescue and dual sweeps on the same #49 inputs.

Repeat --pair RESCUE_DIR DUAL_DIR for independent seed sets. A joint sweep
can use the same directory twice. Keep serial timings and nominal scenes
separate from sensitivity pools. All inputs need --keep-fields.
"""
import argparse
from collections import defaultdict
import csv
import gzip
import itertools
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lab"))
import rescue_report as report
import sensitivity as bench


def plan(root):
    p = json.loads((root / "plan.json").read_text(encoding="utf8"))
    if p["reference"] != "pulse-registered-v1" or p["target"] != .9:
        raise ValueError(f"Expected pulse-registered-v1 and a 90% threshold in {root}")
    for scene, settings in p["scenes"].items():
        if settings != list(bench.SCENES[scene]):
            raise ValueError(f"Different scene parameters for {scene} in {root}")
    for key in ("standards", "widths", "seeds", "cnr", "trials"):
        if len(set(p[key])) != len(p[key]):
            raise ValueError(f"Duplicate {key} in {root}")
        p[key].sort()
    return p


def archive(root, trial):
    # load verifies the pin, entire grid, A digest, field order, aggregate
    # counts and zero holds. Keep individual fields for three-way losses.
    verified = iter(report.load(root, trial))
    runs = {}
    with gzip.open(root / "fields.csv.gz", "rt", newline="") as f:
        records = csv.DictReader(f)
        for pair in bench.run.records(root / "pairs.csv"):
            fields = list(itertools.islice(records, 2 * int(pair["fields"])))
            if pair["trial"] != trial:
                continue
            mode, db, result = next(verified)
            key = (*mode, int(pair["seed"]), db)
            if pair["includes_phase"] != "1" or int(pair["blocks"]) <= 0:
                raise ValueError(f"Missing RF timing at {key}")
            if mode[0] in bench.FAST and int(pair["soft_fm"]):
                raise ValueError(f"Fast-control soft FM activated at {key}")
            runs[key] = pair, fields, result
    if next(verified, None) is not None:
        raise ValueError(f"Unmatched verified results in {root}")
    return runs


def diff(tag, old, new, losses):
    rp, r, _ = old
    dp, d, _ = new
    if rp["baseline"] != dp["baseline"] or rp["blocks"] != dp["blocks"]:
        raise ValueError(f"Changed #49 observations or block count at {tag}")
    out = dict(rescue_different=0, dual_different=0, lost_vs_rescue=0, detail_lost_vs_rescue=0)
    for prev, b, a, c in zip(r[::2], r[1::2], d[::2], d[1::2], strict=True):
        # changed_y and changed_uv independently compare each B to its A.
        for name, base, field in (("rescue", prev, b), ("dual", a, c)):
            different = int(field["changed_y"]) or int(field["changed_uv"])
            if different or not bench.identical_intervals([base, field]):
                out[name+"_different"] += 1
        stock, rescue, dual = [bench.rates([field])[:2] for field in (a, b, c)]
        out["lost_vs_rescue"] += rescue[0] > dual[0]
        out["detail_lost_vs_rescue"] += rescue[1] > dual[1]
        if any(x > z or y > z for x, y, z in zip(stock, rescue, dual)):
            row = dict(**tag, interval=a["interval"])
            for name, status, field in zip(("stock", "rescue", "dual"), (stock, rescue, dual), (a, b, c)):
                row[name] = ("miss", "usable", "detail")[sum(status)]
                row[name+"_mae"] = field["y_mae"]
            losses.append(row)
    return out


def times(tag, r, d):
    row = dict(**tag, blocks=d["blocks"])
    for name, pair in (("rescue", r), ("dual", d)):
        for key in ("soft_fm", "Amean_us", "Ap99_us", "Amax_us", "Bmean_us", "extra_us", "Bp99_us", "Bmax_us", "row_delta_us"):
            if not math.isfinite(float(pair[key])):
                raise ValueError(f"Invalid {key} at {tag}")
            row[name+"_"+key] = pair[key]
    row["extra_saved_us"] = round(float(r["extra_us"]) - float(d["extra_us"]), 6)
    return row


def compare(pairs, subset=False):
    groups = defaultdict(list)
    settings, seen = {}, set()
    summary, crossings, timing, losses = [], [], [], []
    for left, right in pairs:
        p, q = plan(left), plan(right)
        for k in ("fields", "warmup", "strength", "nominal"):
            if p[k] != q[k]:
                raise ValueError(f"Different {k} in {left} and {right}")
        for k in ("scenes", "standards", "widths", "seeds", "cnr"):
            if p[k] != q[k] and not (subset and set(q[k]) <= set(p[k])):
                raise ValueError(f"Different {k} in {left} and {right}")
        serial = p["jobs"] == q["jobs"] == 1
        dataset = "serial" if serial else "nominal" if p["nominal"] else "sweep"
        rescue, dual = archive(left, "rescue"), archive(right, "dual")
        if not dual.keys() <= rescue.keys() or (not subset and rescue.keys() != dual.keys()):
            raise ValueError(f"Different conditions in {left} and {right}")
        for key, new in dual.items():
            scene, std, mhz, seed, cnr = key
            old = rescue[key]
            group = dataset, scene, std, mhz
            config = [q[k] for k in ("cnr", "fields", "warmup", "strength", "nominal")]
            if config != settings.setdefault(group, config):
                raise ValueError(f"Incompatible grids or settings in {group}")
            if key in seen:
                raise ValueError(f"Duplicate replay at {key}")
            seen.add(key)
            tag = dict(dataset=dataset, scene=scene, standard=std, mhz=mhz, seed=seed, cnr=cnr)
            changes = diff(tag, old, new, losses)
            groups[group].append((cnr, old[2], new[2], changes))
            if serial:
                timing.append(times(tag, old[0], new[0]))

    for (dataset, scene, std, mhz), runs in sorted(groups.items()):
        tag = dict(dataset=dataset, scene=scene, standard=std, mhz=mhz)
        rescue, dual = [report.pool([r[i] for r in runs]) for i in (1, 2)]
        row = dict(**tag, runs=len(runs), fields=dual["fields"])
        for label, totals, side in (("stock", dual, "A"), ("rescue", rescue, "B"), ("dual", dual, "B")):
            for key in ("valid", "missed", "events", "longest", "detail"):
                row[label+"_"+key] = totals[side+key]
        for key in ("missed_reduction_pct", "events_reduction_pct", "new_failures", "detail_lost",
                    "fast_fields", "fast_differences", "fast_active_blocks"):
            row["dual_"+key] = dual[key]
        for key in runs[0][3]:
            row[key] = sum(r[3][key] for r in runs)
        summary.append(row)

        grid = sorted(set(r[0] for r in runs))
        if len(grid) < 2:
            continue
        for metric in ("usable", "detail"):
            limits = dict(**tag, metric=metric, levels=len(grid), seeds=len(runs)//len(grid))
            for i, name in ((1, "rescue"), (2, "dual")):
                points = [dict(cnr=db, **report.pool([r[i] for r in runs if r[0] == db])) for db in grid]
                bound = report.crossing(points, metric)
                limits.update(stock=bound["A"], stock_reversal=bound["A_reversal"])
                limits[name] = bound["B"]
                limits[name+"_reversal"] = bound["B_reversal"]
                limits[name+"_gain_db"] = bound["gain_db"]
            crossings.append(limits)
    return dict(summary=summary, crossings=crossings, timing=timing, regressions=losses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", nargs=2, type=Path, action="append", metavar=("RESCUE", "DUAL"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--subset", action="store_true", help="Allow a smaller dual grid fully covered by rescue")
    parser.add_argument("--require-parity", action="store_true", help="Require fast controls and exact dual parity")
    args = parser.parse_args()
    try:
        results = compare(args.pair, args.subset)
        args.out.mkdir(parents=True)
        for name, rows in results.items():
            if rows:
                with (args.out / (name+".csv")).open("x", newline="") as f:
                    bench.write_rows(f, rows)
    except (OSError, EOFError, KeyError, ValueError, TypeError, csv.Error) as exc:
        parser.error(str(exc))
    rows = results["summary"]
    fast = sum(r["dual_fast_fields"] for r in rows)
    failures = sum(r["dual_fast_differences"] for r in rows)
    active = sum(r["dual_fast_active_blocks"] for r in rows)
    print(f"{sum(r['runs'] for r in rows)} runs, {fast} fast intervals, {failures} differences, {active} active blocks")
    if args.require_parity and (not fast or failures or active):
        parser.exit(1, "Missing fast controls or dual divergence from #49. Inspect summary.csv\n")


if __name__ == "__main__":
    main()

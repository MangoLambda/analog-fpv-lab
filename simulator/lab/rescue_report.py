# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare a trial to #49 from complete sensitivity.py --keep-fields directories."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

import sensitivity as bench


def evaluate(pair, rows):
    """Reconcile one run before pooling. Outage events cannot span seed or CNR boundaries."""
    n = int(pair["fields"])
    if n < 1 or len(rows) != 2 * n or any(None in r or None in r.values() for r in rows):
        raise ValueError("Invalid field archive or incomplete run")
    for i, (a, b) in enumerate(zip(rows[::2], rows[1::2]), 1):
        if (a["path"] != "A" or b["path"] != "B" or a["interval"] != str(i)
                or any(a[k] != b[k] for k in ("interval", "samples", "changed_y", "changed_uv", "clean_ok"))):
            raise ValueError("Unpaired fields")
    changed = sum(int(a["changed_y"]) + int(a["changed_uv"]) > 0 for a in rows[::2])
    if changed != int(pair["changed"]):
        raise ValueError("Picture changes disagree with pairs.csv")
    if any(float(pair[k+"hold"]) != 0 for k in "AB"):
        raise ValueError("Nonzero row hold")
    out = dict(fields=n, changed=changed, fast_fields=0, fast_differences=0, fast_active_blocks=0)
    if pair["scene"] in bench.FAST:
        out["fast_fields"] = n
        out["fast_active_blocks"] = int(pair["active"])
        if int(pair.get("sync_enabled") or 0) or int(pair.get("rows_enabled") or 0):
            raise ValueError("Fast-control sync or row guard activated")
        out["fast_differences"] = sum(
            not bench.identical_intervals([a, b]) or int(a["changed_y"]) + int(a["changed_uv"]) > 0
            for a, b in zip(rows[::2], rows[1::2]))
    paired = []
    for index, side in enumerate("AB"):
        fields = rows[index::2]
        valid = sum(x["valid"] == "1" for x in fields)
        usable, detail, longest = bench.rates(fields)
        counts = dict(valid=valid, usable=usable, detail=detail, outage=longest)
        if any(int(pair[side+k]) != v for k, v in counts.items()):
            raise ValueError(f"{side} counts disagree with pairs.csv")
        statuses = [bench.rates([x])[:2] for x in fields]
        events = sum(not ok for ok, _ in itertools.groupby(u for u, _ in statuses))
        paired.append(statuses)
        for key, value in dict(valid=valid, missed=n-usable, detail=detail, longest=longest, events=events).items():
            out[side+key] = value
    both = list(zip(*paired))
    out["rescued"] = sum(b[0] > a[0] for a, b in both)
    out["new_failures"] = sum(a[0] > b[0] for a, b in both)
    out["detail_gained"] = sum(b[1] > a[1] for a, b in both)
    out["detail_lost"] = sum(a[1] > b[1] for a, b in both)
    return out


def load(root, trial):
    plan = json.loads((root / "plan.json").read_text(encoding="utf8"))
    if plan["receiver"] != bench.PIN or plan["cp_sha256"] != bench.CP_DIGEST:
        raise ValueError(f"{root} used a different reference")
    if trial not in plan["trials"] or not plan["keep_fields"]:
        raise ValueError(f"Expected trial {trial} and --keep-fields in {root}")
    expected = set(itertools.product(plan["scenes"], plan["standards"], plan["widths"],
                                     plan["seeds"], plan["cnr"]))
    if not expected:
        raise ValueError("Empty grid")
    prefix = ("scene", "standard", "mhz", "seed", "cnr", "trial")
    with gzip.open(root / "fields.csv.gz", "rt", newline="") as f:
        records = csv.DictReader(f)
        for pair in bench.run.records(root / "pairs.csv"):
            rows = list(itertools.islice(records, 2 * int(pair["fields"])))
            if any(r[k] != pair[k] for r in rows for k in prefix):
                raise ValueError(f"Mismatched archive in {root}")
            if pair["trial"] != trial:
                continue
            scene, cnr = pair["scene"], float(pair["cnr"])
            key = scene, pair["standard"], int(pair["mhz"]), int(pair["seed"]), None if plan["nominal"] else cnr
            if key not in expected or (plan["nominal"] and cnr != plan["scenes"][scene][1]):
                raise ValueError(f"Unexpected or duplicate condition {key}")
            expected.remove(key)
            if any(float(pair[k]) != plan[k] for k in ("fields", "warmup", "strength")):
                raise ValueError(f"Run settings differ from plan in {root}")
            # Reproduce sensitivity.trial_result's upstream fingerprint without archive metadata.
            omit = {*prefix, "latency_us", "changed_y", "changed_uv"}
            identity = [[v for k, v in r.items() if k not in omit] for r in rows[::2]]
            if hashlib.sha256(json.dumps(identity).encode()).hexdigest()[:24] != pair["baseline"]:
                raise ValueError(f"Baseline mismatch at {key}")
            yield key[:3], cnr, evaluate(pair, rows)
        if expected or next(records, None) is not None:
            raise ValueError(f"Incomplete sweep or unpaired archive tail in {root}")


def reduction(a, b):
    return round(100 * (a-b) / a, 4) if a else ""


def pool(runs):
    total = dict(runs=len(runs))
    for k in runs[0]:
        combine = max if k.endswith("longest") else sum
        total[k] = combine(r[k] for r in runs)
    for s in "AB":
        total[s+"miss_pct"] = round(100 * total[s+"missed"] / total["fields"], 4)
    for k in ("missed", "events"):
        total[k+"_reduction_pct"] = reduction(total["A"+k], total["B"+k])
    return total


def crossing(points, metric):
    """Sampled stable 90% crossings. Flag pass-then-fail reversals even if the last point passes."""
    result = dict(metric=metric)
    brackets = []
    for side in "AB":
        rates = []
        for p in points:
            hits = p[side+"detail"] if metric == "detail" else p["fields"] - p[side+"missed"]
            rates.append((p["cnr"], hits / p["fields"]))
        result[side] = bench.crossing(rates, .9)
        result[side+"_reversal"] = int(any(a >= .9 > b for (_, a), (_, b) in itertools.pairwise(rates)))
        rejects = [db for db, r in rates if r < .9]
        if rejects and rejects[-1] < rates[-1][0] and not result[side+"_reversal"]:
            brackets.append((rejects[-1], next(db for db, _ in rates if db > rejects[-1])))
    result.update(gain_db="", gain_low_db="", gain_high_db="")
    if len(brackets) == 2:
        (a0, a1), (b0, b1) = brackets
        result.update(gain_db=round(a1-b1, 6), gain_low_db=round(a0-b1, 6), gain_high_db=round(a1-b0, 6))
    return result


def report(roots, trial, pool_scene=None):
    outages, points, limits = [], [], []
    if len({r.name for r in roots}) != len(roots):
        raise ValueError("Sweep folders need distinct names")
    references = {json.loads((root / "plan.json").read_text(encoding="utf8")).get("reference", "upstream")
                  for root in roots}
    if len(references) != 1:
        raise ValueError("Report different clean-reference decoders separately")
    if pool_scene:
        seeds, settings = set(), []
        for root in roots:
            plan = json.loads((root / "plan.json").read_text(encoding="utf8"))
            if pool_scene not in plan["scenes"] or seeds.intersection(plan["seeds"]):
                raise ValueError("Pooling needs the requested scene and disjoint seeds in each sweep")
            seeds.update(plan["seeds"])
            settings.append([plan[k] for k in ("fields", "warmup", "standards", "widths", "cnr", "strength")]
                            + [plan["scenes"][pool_scene]])
        if any(s != settings[0] for s in settings):
            raise ValueError("Pooling needs identical scene parameters, modes, CNR grid and sampling")
    groups = [("pooled", roots)] if pool_scene else [(r.name, [r]) for r in roots]
    for dataset, sources in groups:
        modes, grids = defaultdict(list), defaultdict(lambda: defaultdict(list))
        for root in sources:
            for (scene, std, mhz), db, run in load(root, trial):
                if pool_scene and scene != pool_scene:
                    continue
                modes[std, mhz].append(run)
                grids[std, mhz, scene][db].append(run)
        for (std, mhz), runs in sorted(modes.items()):
            tag = dict(dataset=dataset, trial=trial, reference=next(iter(references)), standard=std, mhz=mhz)
            outages.append(dict(**tag, scene="all", **pool(runs)))
        for (std, mhz, scene), grid in sorted(grids.items()):
            tag = dict(dataset=dataset, trial=trial, reference=next(iter(references)), standard=std, mhz=mhz, scene=scene)
            outages.append(dict(**tag, **pool(list(itertools.chain.from_iterable(grid.values())))))
            series = [dict(**tag, cnr=db, **pool(grid[db])) for db in sorted(grid)]
            points.extend(series)
            if len(series) > 1:
                for metric in ("usable", "detail"):
                    limits.append(dict(**tag, levels=len(series), runs_per_level=series[0]["runs"],
                                       fields_per_level=series[0]["fields"], **crossing(series, metric)))
    return outages, points, limits


def markdown(rows, limits):
    fast = sum(r["fast_fields"] for r in rows)
    difference = sum(r["fast_differences"] for r in rows)
    active = sum(r["fast_active_blocks"] for r in rows)
    controls = (f"Fast controls covered {fast:,} intervals with {difference:,} differences and {active:,} active blocks. "
                "The comparison includes pixels, lock and sample timing, excluding host execution time. "
                if fast else "No fast controls were scored. ")

    def counts(r, key):
        pct = r[key+"_reduction_pct"]
        suffix = "" if pct == "" else f" ({pct:.1f}%)"
        return f"{r['A'+key]} → {r['B'+key]}{suffix}"

    lines = [
        f"# {rows[0]['trial']} compared with #49",
        "",
        f"Paired simulation against `{bench.PIN}` with clean reference `{rows[0]['reference']}`. "
        "Values read #49 (A) → trial (B). "
        "Every scored interval counts, including gaps and missing pictures. "
        "The original one-line phase tolerance applies without image realignment.",
        "",
        controls + "Both paths reported zero row hold. Physical glass-to-glass latency remains unmeasured.",
        "",
        "## Outages across each dataset",
        "",
        "Usability requires a valid interval and luma MAE below 25. An event is a contiguous run of misses "
        "within one replay. A miss at the start counts as an event. Longest is measured in intervals. "
        "Splitting a long outage can increase event count even when missed time falls. "
        "Percentages show reductions from #49. Negative values mean more failures.",
        "",
        "| Dataset | Mode | Intervals | Missed | Events | Longest | Rescued | New misses | Detail gained / lost |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(f"| {r['dataset']} | {r['standard']} {r['mhz']} MHz | {r['fields']} | "
                     f"{counts(r, 'missed')} | {counts(r, 'events')} | "
                     f"{r['Alongest']} → {r['Blongest']} | {r['rescued']} | {r['new_failures']} | "
                     f"{r['detail_gained']} / {r['detail_lost']} |")
    lines += ["", "Detail requires usability, luma MAE below 10, wire retention ≥75% and OSD retention ≥90%. "
              "See [outages.csv](outages.csv) for per-scene rates and [points.csv](points.csv) for every CNR. "
              "A blank percentage reduction means zero baseline failures. Totals reflect this test mix.", ""]
    if limits:
        lines += [
            "## 90% usability threshold",
            "",
            "The first passing CNR sustained at all higher sampled levels is reported in dB. "
            "Bounds indicate censoring. A pass followed by a failure marks a reversal. "
            "Gains are omitted for either case. Grid bounds assume a single crossing between adjacent levels. "
            "They do not measure statistical uncertainty. Intervals from one flight are correlated. "
            "See [crossings.csv](crossings.csv) for the separate detail threshold.",
            "",
            "| Dataset | Mode | Scene | Levels × intervals | CNR | Gain | Grid bounds | Reversal |",
            "|---|---|---|---:|---:|---:|---:|---|",
        ]
        for r in limits:
            if r["metric"] == "usable":
                reversal = ", ".join(k for k in "AB" if r[k+"_reversal"]) or "—"
                gain, bounds = "—", "—"
                if r["gain_db"] != "":
                    gain = f"{r['gain_db']:g}"
                    bounds = f"({r['gain_low_db']:g}, {r['gain_high_db']:g})"
                lines.append(f"| {r['dataset']} | {r['standard']} {r['mhz']} MHz | {r['scene']} | "
                             f"{r['levels']} × {r['fields_per_level']} | {r['A']} → {r['B']} | "
                             f"{gain} | {bounds} | {reversal} |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sweeps", nargs="+", type=Path)
    p.add_argument("--out", type=Path, required=True, help="New report directory")
    p.add_argument("--trial", default="rescue")
    p.add_argument("--pool-scene", help="Pool one common scene across independent seed sets")
    p.add_argument("--require-parity", action="store_true", help="Require fast controls and strict #49 parity")
    opt = p.parse_args()
    try:
        outages, points, limits = report(opt.sweeps, opt.trial, opt.pool_scene)
        totals = [r for r in outages if r["scene"] == "all"]
        opt.out.mkdir(parents=True)
        for name, data in (("outages", outages), ("points", points), ("crossings", limits)):
            if data:
                with (opt.out / (name + ".csv")).open("x", newline="") as f:
                    bench.write_rows(f, data)
        (opt.out / "README.md").write_text(markdown(totals, limits), encoding="utf-8", newline="\n")
    except (OSError, EOFError, ValueError, KeyError, csv.Error) as exc:
        p.error(str(exc))
    print(f"{sum(r['runs'] for r in totals)} paired runs in {opt.out}")
    if opt.require_parity and (not any(r["fast_fields"] for r in totals)
                               or any(r["fast_differences"] or r["fast_active_blocks"] for r in totals)):
        p.exit(1, "Missing fast controls or divergence from #49. Inspect outages.csv\n")


if __name__ == "__main__":
    main()

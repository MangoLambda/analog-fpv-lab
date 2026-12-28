# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validate the dual archives and pair them with the published rescue sweep."""
import argparse
import csv
from pathlib import Path
import tempfile

from compare import archive, bench, plan
import sensitivity_report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sweeps", nargs="+", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--overlay", type=Path, default=Path(bench.__file__).parent / "evidence/rescue.csv")
    args = p.parse_args()
    rows = []
    for root in args.sweeps:
        ref = plan(root)["reference"]
        for pair, _, _ in archive(root, "dual").values():
            rows.append(dict(pair, reference=ref))
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp) / "dual.csv"
        with candidate.open("w", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        sensitivity_report.render(candidate, args.overlay)
        with args.out.open("xb") as out:
            out.write(candidate.read_bytes())
    print(f"{len(rows)} matched replays written to {args.out}")


if __name__ == "__main__":
    main()

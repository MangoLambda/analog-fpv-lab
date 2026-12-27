# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the clean decoder against transmitted timing. Run from the lab root.

python3 simulator/experiments/rescue/registration.py

This separate diagnostic uses two runs of the upstream receiver with an
identical clean stream and a bypassed antenna adapter. Only the second run
enables pulse registration on the reference. Neither run changes the scorer.
"""
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lab"))
import run
from sweep import reference_flags

WARMUP, FIELDS = 10, 6
HOOK = r"""
    if (p == paths + 2 && phase) {
        int32_t ago = 0;
        float period;
        int locked = fm_cvbs_field(&p->d, &ago, &period);
        printf("%llu %d %d\n", (unsigned long long)p->samples, locked, ago);
    }
"""


def build(directory, enabled):
    src = run.HERE / "stream" / "stream.c"
    tmp = directory / "probe.c"
    text = src.read_text()
    anchor = "    double cost = record(&m->decode, start);"
    if text.count(anchor) != 1:
        raise RuntimeError("Review the stream decoder probe position")
    text = text.replace('#include "stream.h"', '#include "stream.h"\n#include <stdio.h>')
    tmp.write_text(text.replace(anchor, HOOK + anchor))
    binary = directory / ("corrected" if enabled else "upstream")
    sources = [tmp if run.HERE / f == src else run.HERE / f for f in run.MODULES]
    sources += [run.ROOT / f for f in run.COMMON]
    sources += [HERE / name for name in run.experiments.manifest(HERE)["sources"]]
    flags = reference_flags() if enabled else []
    subprocess.run([run.compiler(), *run.FLAGS, *flags, "-DLAB_ANTENNA", "-DRUN_MODE=STREAM_BASE",
                    "-I", src.parent, "-I", HERE, *sources, "-lm", "-o", binary], check=True)
    return binary


def measure(binary, pal, mhz):
    args = ["--trial", str(HERE), "--strength", "0", "--preset", "clean", "--seed", "202612", "--mhz", str(mhz),
            "--warmup", str(WARMUP), "--fields", str(FIELDS)]
    plan, _ = run.configure(run.parser().parse_args(args + (["--pal"] if pal else [])))
    env = dict(os.environ, LAB_ARRAY_PROFILE="standard")
    data = subprocess.run([binary, "-"], input=plan, stdout=subprocess.PIPE,
                          cwd=binary.parent, env=env, check=True).stdout

    # At zero camera ppm, the transmitter emits exactly this many samples
    # per field. Its first broad pulse falls halfway into line 0 on odd
    # fields. Use the transmitter clock, never the recovered line period.
    count = 307200 if pal else 256256
    line = count / (312.5 if pal else 262.5)
    errors = {}
    for record in data.splitlines():
        samples, locked, ago = map(int, record.split())
        field, within = divmod(samples, count)
        expected = within / line + .5 * (field & 1)
        if field >= WARMUP and 12 <= expected < 220:
            if not locked:
                raise AssertionError(("missing lock", pal, mhz, binary.name, field))
            errors.setdefault(field, []).append(ago / line - expected)
    if set(errors) != set(range(WARMUP, WARMUP + FIELDS)) or min(map(len, errors.values())) < 90:
        raise AssertionError("Missing clean observations")
    return [error for field in errors.values() for error in field]


def main():
    print("standard,mhz,observations,upstream_median_lines,corrected_median_lines,corrected_peak_abs_lines")
    with tempfile.TemporaryDirectory() as tmp:
        binaries = [build(Path(tmp), enabled) for enabled in (False, True)]
        for pal in (False, True):
            for mhz in (10, 20):
                stock, corrected = (measure(binary, pal, mhz) for binary in binaries)
                before, after = statistics.median(stock), statistics.median(corrected)
                peak = max(map(abs, corrected))
                print(f"{'PAL' if pal else 'NTSC'},{mhz},{len(stock)},{before:.6f},{after:.6f},{peak:.6f}")
                # Allow channel filter and sync detector delay. Check every
                # observation. An average could mask alternating line errors.
                if len(stock) != len(corrected) or not math.isfinite(peak) or peak >= .05:
                    raise AssertionError("Clean phase disagrees with transmitted timing")
                if not pal and stock != corrected:
                    raise AssertionError("Registration altered clean NTSC timing")


if __name__ == "__main__":
    main()

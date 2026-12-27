# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run sensitivity.py with a timing-corrected scoring reference only.

Run registration.py first to independently compare the clean pulse tracker
to the transmitted clock. Ordinary sensitivity.py runs are never patched.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lab"))
import sensitivity as bench
import run


def reference_flags():
    return [f'-DLAB_REFERENCE_HEADER="{HERE / "sync.h"}"', "-DLAB_REFERENCE_SYNC=rescue_sync"]


def main():
    if "--trials" in sys.argv:
        raise SystemExit("This diagnostic builds only the rescue experiment.")
    sys.argv.extend(["--trials", "rescue"])
    run.FLAGS.extend(reference_flags())
    bench.main(reference="pulse-registered-v1")


if __name__ == "__main__":
    main()

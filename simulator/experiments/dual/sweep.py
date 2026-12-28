# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare dual with #49 using the same registered clean clock as rescue."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lab"))
import run
import sensitivity as bench


def reference_flags():
    header = HERE.parent / "rescue" / "sync.h"
    return [f'-DLAB_REFERENCE_HEADER="{header}"', "-DLAB_REFERENCE_SYNC=rescue_sync"]


if __name__ == "__main__":
    if "--trials" not in sys.argv:
        sys.argv.extend(["--trials", "dual"])
    run.FLAGS.extend(reference_flags())
    bench.main(reference="pulse-registered-v1")

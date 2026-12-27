# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the same input conditions as the rank-one variant."""
from pathlib import Path
import runpy

verify = runpy.run_path(str(Path(__file__).resolve().parents[1] / "covmrc/checks.py"))["verify"]
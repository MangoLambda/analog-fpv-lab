# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verify the pinned OpenOFDM assembler and simulator used in offline tests."""
import hashlib
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DSP = Path(os.environ.get("OPENOFDM", HERE.parents[4] / "ceva-openofdm")) / "dsp"
for name, digest in {
    "dsp_container": "0117b87901c2588ea19feb284423618eb96b8622fafecf45d3cc36ccb31b47e8",
    "ceva_asm": "be3cf183a7441eacc7d294937b67766c3d77266698aac78b95b45839497ec744",
    "ceva_sim": "553294f11bfec0ed770c15904479abb6e59abbfb5715f5b832c59785dbc29507",
}.items():
    path = DSP / f"{name}.py"
    if not path.is_file() or hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
        sys.exit(f"Expected {path} from OpenOFDM 4790ad2. See README.md.")
sys.path.insert(0, str(DSP.resolve()))
import ceva_asm as ca
import ceva_sim as cs

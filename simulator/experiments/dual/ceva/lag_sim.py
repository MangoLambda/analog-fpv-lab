# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline CEVA-XC angle microbenchmark. No input files or radio access."""
import itertools
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

from offline import ca, cs

HERE = Path(__file__).resolve().parent
ORIGIN = 0x2c0
TABLE = 0x28400
ANGLES = [round(math.atan(2 ** -k) * 65536 / math.tau) for k in range(1, 7)]
CONSTANTS = [8192 + sum(ANGLES), *(2 * a for a in ANGLES), 128]
DATA = b"".join(struct.pack("<H", n) * 32 for n in CONSTANTS)


def prime(a):
    """Load the positive angle and all six negative corrections once."""
    a.mov32_r(TABLE, 7)
    a.vmovi(-15, 1)
    a.vmovi(15, 2)
    for reg in (5, *range(10, 16)):
        a.vlddw(7, reg, mode="s0")
    a.nop(5)


def emit(a):
    """Two normalized input planes v0 and v1, unsigned result in v2."""
    a.vshiftw(0, 1, 3)
    a.vshiftw(1, 1, 4)
    a.vlddw(7, 2)                 # Rounding constant
    a.vxor(3, 0, 0)
    a.vxor(4, 1, 1)
    a.vxor(3, 4, 4)               # Negate if the signs differ
    a.vshiftw(3, 2, 3)            # Half turn on negative I
    a.vaddsub16(1, 0, 0, 1)
    # Leave at least four packets between the initial difference and its sign
    # test, including the quadrant and rounding adjustments.
    a.vmovi(-1, 0)
    a.vsub16(3, 4, 3)
    a.nop(2)
    a.vadd16(3, 2, 3)
    for k in range(1, 6):
        a.vshiftw(1, 1, 6)
        if k < 5:
            a.vshiftw(1, 0, 7)
        a.vshiftw(0, 0, 8)
        a.vmovi(-k - 1, 0)
        # Apply the two's-complement correction to the destination
        # while the shifted source is becoming ready.
        a.vadd16(1, 6, 1)
        a.vxor(8, 6, 8)
        if k < 5:
            a.vxor(7, 6, 7)
            a.vsub16(0, 6, 0)
        a.vand(9 + k, 6, 9)
        if k == 5:
            a.nop(1)
        a.vsub16(1, 8, 1)
        if k < 5:
            a.vadd16(0, 7, 0)
        else:
            a.vmovi(-8, 0)
        a.vsub16(5 if k == 1 else 2, 9, 2)
    # The sixth turn needs only the sign of the fifth residual.
    a.vshiftw(1, 1, 6)
    a.nop(2)
    a.vand(15, 6, 9)
    a.nop(2)
    a.vsub16(2, 9, 2)
    a.nop(2)
    a.vxor(2, 4, 2)
    a.nop(2)
    a.vadd16(2, 3, 2)
    a.nop(2)
    a.vshiftw(2, 0, 2, logical=True)
    a.nop(2)


def inputs():
    edges = (0, 1, -1, 2, -2, 63, -64, 8191, -8192, 16383, -16384, 65536,
             -(2**29), 2**29, -(2**31), 2**31-1)
    yield from itertools.product(edges, repeat=2)
    for n in range(4096):
        angle = n * math.tau / 4096
        scale = 1 << (n % 30)
        yield round(scale * math.cos(angle)), round(scale * math.sin(angle))
    rng = random.Random(9001)
    for _ in range(8192):
        x, y, u, v = (rng.randrange(-16384, 16384) for _ in range(4))
        yield x*u + y*v, x*v - y*u


def normalized(i, q):
    # The C model extracts the same bits without signed left shifts.
    n = max(abs(2*i + 1), abs(2*q + 1))
    shift = max(n.bit_length() - 13, -11)

    def component(x):
        mag = abs(2*x + 1)
        value = mag >> shift if shift >= 0 else mag << -shift
        return ~value if x < 0 else value

    return component(i), component(q)


def scalar(points, fixed=False):
    """Compile the exact C function used by the lab in a temporary process."""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "angle"
        program = b"""#include "lag.h"
        #include <stdio.h>
        int main(void) {
            int i,q;
            while (scanf("%d%d",&i,&q)==2) printf("%d\\n",dual_lag_phase(i,q));
            return ferror(stdin) || ferror(stdout);
        }
        """
        if fixed:
            program = program.replace(b"dual_lag_phase(i,q)", b"dual_lag_turn(i>>4,q>>4)")
        subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-O3", "-I", HERE, "-x", "c", "-", "-o", exe], input=program, check=True)
        data = "".join(f"{i} {q}\n" for i, q in points)
        return list(map(int, subprocess.check_output([exe], input=data, text=True).split()))


def simulate(points):
    if not __debug__:
        sys.exit("Run without -O to enable simulator assertions.")
    a = ca.CevaAsm(ORIGIN)
    a.vec_init()
    init = a.pc
    prime(a)
    start = a.pc
    emit(a)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    sim = cs.CevaSim(code, base_addr=ORIGIN, strict_timing=True)
    sim.load_bytes(TABLE, DATA)
    sim.run(stop_at={init})
    sim.sc[24] = 64
    before = sim.pkt
    sim.run(start_addr=init, stop_at={start})
    setup = sim.pkt - before
    saved = [sim.vreg[k][:] for k in (5, *range(10, 16))]
    assert len(points) % 32 == 0
    output, counts = [], set()
    for first in range(0, len(points), 32):
        batch = points[first:first + 32]
        lanes = batch
        for r, plane in enumerate(zip(*lanes)):
            sim.vreg[r] = list(struct.unpack("<16I", struct.pack("<32h", *plane)))
        before = sim.pkt
        sim.run(start_addr=start, stop_at={end}, max_packets=before + 140)
        counts.add(sim.pkt - before)
        assert not sim.halted and not sim.hazards
        assert [sim.vreg[k] for k in (5, *range(10, 16))] == saved
        result = struct.unpack("<32H", struct.pack("<16I", *sim.vreg[2]))
        output.extend(result)
    assert len(counts) == 1
    packets = counts.pop()
    assert packets <= 89 and setup <= 15
    return output, (packets, setup, start-init, end-start)


def main():
    points = list(inputs())
    output, stats = simulate([normalized(*p) for p in points])
    assert output == scalar(points)
    errors = [abs((angle - math.atan2(q+.5, i+.5)*256/math.tau + 128) % 256 - 128)
              for angle, (i,q) in zip(output, points)]
    assert max(errors) <= 2
    print(f"{len(points)} normalized C matches. Phase byte error mean {sum(errors)/len(errors):.3f}, "
          f"max {max(errors):.3f}.")
    rng = random.Random(4921)
    for span in (128, 3):
        iq = [(rng.randrange(-span, span), rng.randrange(-span, span)) for _ in range(8195)]
        pairs = []
        for k in range(8192):
            x, y = (a+b for a,b in zip(iq[k], iq[k+1]))
            u, v = (a+b for a,b in zip(iq[k+2], iq[k+3]))
            pairs.append((x*u + y*v, x*v - y*u))
        fixed, cost = simulate([(r>>4, s>>4) for r,s in pairs])
        assert fixed == scalar(pairs, True) and cost == stats
        errors = [abs((angle - math.atan2(s, r)*256/math.tau + 128) % 256 - 128)
                  for angle,(r,s) in zip(fixed,pairs) if r or s]
        print(f"{len(fixed)} fixed C matches on [-{span},{span-1}]. Nonzero products {len(errors)}, "
              f"angle error mean {sum(errors)/len(errors):.3f}, max {max(errors):.3f}.")
    packets, setup, pre, body = stats
    print(f"Setup {setup} packets. Per 32 lanes {packets} packets. For 1920 angles {60*packets} plus setup.")
    print(f"Code {pre} setup + {body} kernel bytes, constants {len(DATA)} bytes.")


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline dot-product and energy microbenchmark for the 4-sample tone groups."""
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from offline import ca, cs

ORIGIN, SIGNAL, COEFF, DOT, ENERGY = 0x1000, 0x20000, 0x22000, 0x24000, 0x25000
N = 1920
ORDER = tuple(4*(lane % 4) + lane//4 for lane in range(16))


def build(up, period):
    a = ca.CevaAsm(ORIGIN)
    a.vec_init()
    a.vlbf(1, "vps0")  # complex product >> 15
    a.vlbf(3, "vmsn0")
    a.mov32_d(N//64-1, 3)
    a.mov32_r(64, "s0")
    for reg, addr in enumerate((SIGNAL, COEFF, DOT, ENERGY)):
        a.mov32_r(addr, reg)
    a.mov32_r(-period//64, 4)
    a.vmovi(up, 0)
    a.vmovi(up+1, 1)
    a.vmovi(6-2*up, 2)
    a.mov_lci0(3)
    a.nop(4)
    a.bkrep("last")
    body = a.pc

    # Four rows of 16 IQ pairs. Coefficients already have the output layout.
    for k in range(4):
        a.pkt(ca.enc_vlddw(0, k, mode="s0"), ca.enc_vlddw(1, k+8, mode="s0", unit=1))
    for col in (0, 2, 4, 6):
        a.vtransdw(0, 1, 2, 3, col, 4+(col&2), 5+(col&2), col//4)
    a.adds_r(4, 1, 4)
    for k in range(4):
        # Preserve each original sample until its second energy shift.
        a.pkt(ca.enc_va_vmpyxp(4+k, 8+k, 8+k, conj=False),
              ca.enc_vb_vshiftw(4+k, 0, k))
    for k in range(4):
        a.vshiftw(4+k, 1, 4+k)
    for k in range(4):
        # (128*z * conj(256*z)) >> 15 = |z|^2 for IQ8 z.
        # 32768 packs as 0x00008000, correctly positive with vadd32.
        a.vmpyxp_conj(k, 4+k, k)
    a.vadd16(8, 9, 8)
    a.vadd16(10, 11, 10)
    a.vadd32(0, 1, 0)
    a.cmpzs(4, "prg1", neq=True)
    a.vadd32(2, 3, 2)
    a.vadd16(8, 10, 8)
    a.vstdw(8, 2, mode="s0")
    a.vadd32(0, 2, 0)
    a.br("ready", cc="prg1")
    a.mov32_r(COEFF, 1)
    a.mov32_r(-period//64, 4)
    a.label("ready")
    a.nop(1)
    a.vshift(0, 2, 0)
    a.label("last")
    a.vstdw(0, 3, mode="s0")
    a.nop(2)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    return code, body, end


def scalar(exe, pal, iq):
    """Use the current C implementation as the oracle, before lane permutation."""
    data = "".join(f"{i} {q}\n" for i, q in iq)
    rows = subprocess.check_output([exe, str(int(pal))], input=data, text=True).splitlines()
    if len(rows) != N//4:
        raise AssertionError("Truncated scalar reference")
    return [tuple(map(int, row.split())) for row in rows]


def check(exe, z, pal, up):
    turns, period = (63, 320) if pal else (49, 256)
    code, body, end = build(up, period)
    sim = cs.CevaSim(code, base_addr=ORIGIN, strict_timing=True)
    iq = [(i << (7-up), q << (7-up)) for i, q in z]
    coeff = [(round(8192*math.cos(t)), round(8192*math.sin(t)))
             for t in (math.tau*turns*k/period for k in range(period))]
    table = b"".join(struct.pack("<hh", *coeff[j+4*lane+k])
                     for j in range(0, period, 64) for k in range(4) for lane in ORDER)
    sim.load_bytes(SIGNAL, b"".join(struct.pack("<hh", *x) for x in iq))
    sim.load_bytes(COEFF, table)
    setup = sim.run(stop_at={body})
    total = sim.run(start_addr=body, stop_at={end})
    if sim.halted or sim.hazards or sim.sc[:4] != [SIGNAL+4*N, COEFF+4*(N%period), DOT+N, ENERGY+N]:
        raise AssertionError("Unexpected simulator state or memory span")
    expect = scalar(exe, pal, iq)
    for n in range(N//4):
        group = (n//16)*16 + ORDER[n%16]
        result = (*struct.unpack("<hh", sim.dump_bytes(DOT+4*n, 4)), sim.read_u32(ENERGY+4*n))
        if result != expect[group]:
            raise AssertionError((pal, up, group, result, expect[group]))
    return setup, total-setup, end-ORIGIN, len(table)


def cases(pal):
    rng = random.Random(4957)
    yield [(rng.randrange(-128, 128), rng.randrange(-128, 128)) for _ in range(N)]
    yield [(-128, -128)]*N
    yield [(0, 0), (1, -1), (0, -1), (0, 0)]*(N//4)
    omega = 1.24 if pal else 1.20
    yield [(round(120*math.cos(k*omega)), -round(120*math.sin(k*omega))) for k in range(N)]


def main():
    program = rb"""
#include "tone.h"
#include <stdio.h>
int main(int argc, char **argv) {
    tone_table t;
    if (argc != 2) return 1;
    tone_init(&t, argv[1][0] == '1');
    for (int at = 0; ; at = (at + GROUP) % t.period) {
        int16_t i[GROUP], q[GROUP];
        for (int k = 0; k < GROUP; ++k)
            if (scanf("%hd%hd", &i[k], &q[k]) != 2) return k || ferror(stdin);
        tone_sum g = tone_four(i, q, &t, at);
        printf("%d %d %d\n", g.r, g.s, g.power);
    }
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "oracle"
        subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O3", "-I", HERE.parents[1],
                        "-x", "c", "-", "-lm", "-o", exe], input=program, check=True)
        for pal in (False, True):
            runs = [check(exe, z, pal, up) for z in cases(pal) for up in range(4)]
            if len(set(runs)) != 1:
                raise AssertionError("Unexpected timing variation")
            init, packets, size, table = runs[0]
            print(f"{'PAL' if pal else 'NTSC'}  {len(runs)*N//4} groups match C, "
                  f"{init} setup + {packets} loop = {init+packets} packets per {N} samples, "
                  f"{size} code bytes, {table} coefficient bytes")


if __name__ == "__main__":
    main()

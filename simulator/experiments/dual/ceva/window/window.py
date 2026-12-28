# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline CEVA-XC 24-sample confidence detector from four-sample groups."""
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

ORIGIN = 0x1000
REAL, IMAG, POWER, WEIGHTS, TABLE = 0x20000, 0x21000, 0x22000, 0x23000, 0x24000
CONSTANTS = (4, 65535, 128, 127, 1, 16, 0)
COUNT = 480


def six_groups(a):
    # Six overlapping reads of sixteen words advance 5*4 + 44 bytes.
    for k, shift in enumerate((-3, -8, 16, 2)):
        a.pkt(ca.enc_vb_vmovi(shift, k), ca.enc_vlddw(k%3, k, mode="s1"))
    for j in range(14):
        k, nxt = j%3, (j+1)%3
        a.pkt(ca.enc_vb_alu("vadd32", k, 3+k, k),
              ca.enc_vlddw(nxt, 3+nxt, mode="s2" if j >= 11 else "s1"))
    a.vadd32(2, 5, 2)


def energy(a):
    # v0,1,2 are signed real sum, imaginary sum and total power.
    a.vlbf(3, "vps0")
    a.vadd32(8, 0, 0)
    a.vadd32(8, 1, 1)
    a.vadd32(2, 2, 3)
    a.vshift(0, 0, 0)
    a.vshift(1, 0, 1)
    a.vshift(2, 3, 2)
    a.vand(9, 0, 0)
    a.vshift(1, 2, 1)
    a.vadd32(2, 3, 2)
    a.vmovi(7, 0)
    a.vxor(0, 1, 0)
    a.vadd32(10, 2, 2)
    a.vmpyxp_conj(0, 0, 1)  # high part = square >> 14
    a.vlbf(12, "vps0")
    a.vshift(2, 1, 2)      # p = (6*power+128) >> 8
    a.vmovi(-1, 1)
    a.vmovi(3, 2)
    a.vshift(1, 0, 1)
    a.vmpyxp_conj(0, 0, 0)  # low part = square >> 7, keep 7 bits
    a.vshift(2, 2, 4)
    a.vshift(2, 3, 3)
    a.vadd32(2, 2, 5)
    a.vadd32(4, 2, 7)
    a.vand(11, 0, 0)
    a.vsub32(14, 2, 6)
    a.vshift(7, 2, 7)
    a.vadd32(1, 0, 0)
    a.vmovi(-31, 0)
    a.vadd32(7, 2, 7)     # 73*p
    a.vadd32(12, 0, 0)
    a.vmovi(4, 3)
    a.vshift(6, 0, 6)     # -1 if p != 0
    a.vshift(0, 1, 0)     # mag = (square + 128) >> 8
    a.vshift(2, 3, 1)     # 16*p
    a.nop(1)
    a.vshift(0, 3, 15)    # 16*mag
    a.vshift(0, 2, 2)     # 8*mag
    a.nop(1)
    a.vadd32(15, 0, 15)
    a.nop(2)
    a.vadd32(15, 2, 15)   # 25*mag
    a.nop(2)
    a.vshift(15, 3, 0)
    a.nop(2)
    a.vsub32(0, 7, 0)     # v - 16*p, where v = 400*mag - 57*p


def threshold(a):
    # A failed comparison contributes its negative bit weight. Lower
    # comparisons saturate at 15. v >= 32*p adds one further step.
    a.nop(2)
    a.vshift(0, 0, 7)     # reject 16*p
    a.vsub32(0, 1, 15)    # v - 32*p
    a.vsub32(0, 4, 0)
    a.vand(7, 1, 1)       # restore previous subtraction if rejected
    a.vshift(15, 0, 15)
    a.vadd32(7, 7, 7)
    a.vadd32(1, 0, 0)     # trial for 8*p
    a.vadd32(13, 15, 15)  # add 15 or 16 after all comparisons
    a.nop(1)
    for step, nxt in ((4, 3), (3, 5)):
        a.vshift(0, 0, 2)
        a.vsub32(0, nxt, 0)
        a.nop(1)
        a.vand(2, step, step)
        a.vadd32(7, 2, 7)
        a.nop(1)
        a.vadd32(step, 0, 0)
        a.vadd32(7, 7, 7)
        a.nop(1)
    a.vshift(0, 0, 2)
    a.nop(1)
    a.vadd32(7, 15, 7)
    a.nop(2)
    a.vadd32(7, 2, 7)
    a.nop(2)
    a.vand(6, 7, 7)       # force zero if rounded power is zero
    a.nop(2)
    a.vshift(7, 2, 7)


def build():
    a = ca.CevaAsm(ORIGIN)
    a.vec_init()
    a.vlbf(3, "vmsn0")
    a.mov32_d(COUNT//16-1, 3)
    for k, step in enumerate((64, 4, 44)):
        a.mov32_r(step, f"s{k}")
    for k, addr in enumerate((REAL, IMAG, POWER, WEIGHTS, TABLE)):
        a.mov32_r(addr, k)
    a.nop(2)
    for k in range(len(CONSTANTS)):
        a.vlddw(4, 8+k, mode="s0")
    a.mov_lci0(3)
    a.nop(4)
    a.bkrep("last")
    body = a.pc
    six_groups(a)
    energy(a)
    threshold(a)
    a.label("last")
    a.vstdw(7, 3, mode="s0")
    a.nop(2)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    return code, body, end


def check(groups, expected):
    code, body, end = build()
    sim = cs.CevaSim(code, base_addr=ORIGIN, strict_timing=True)
    table = b"".join(struct.pack("<I", v)*16 for v in CONSTANTS)
    sim.load_bytes(TABLE, table)
    for addr, plane in zip((REAL, IMAG, POWER), zip(*groups)):
        sim.load_bytes(addr, struct.pack(f"<{COUNT+5}i", *plane))
    init = sim.run(stop_at={body})
    total = sim.run(start_addr=body, stop_at={end})
    if sim.halted or sim.hazards or sim.sc[:4] != [x+4*COUNT for x in (REAL, IMAG, POWER, WEIGHTS)]:
        raise AssertionError("Unexpected simulator state or memory span")
    for j in range(COUNT):
        actual = sim.read_u32(WEIGHTS+4*j)
        if actual != expected[j]:
            raise AssertionError((j, actual, expected[j], groups[j:j+6]))
    return init, total-init, end-ORIGIN


def fixtures(pal):
    rng = random.Random(853)
    n = 4*(COUNT+5)
    omega = math.tau*(63/320 if pal else 49/256)
    for up in range(4):
        for strength in (0, 18, 28, 40, 64):
            pair = lambda j: (round(strength*math.cos(j*omega)), -round(strength*math.sin(j*omega)))
            yield [tuple((x+rng.randrange(-63, 64)) * (128 >> up) for x in pair(j))
                   for j in range(n)]
    yield [(-16384, -16384)] * n
    yield [(0, 0)] * n
    yield [(16, 0), (0, -16), (-16, 0), (0, 16)]*(n//4)
    yield [(16256 if math.cos(j*omega) > 0 else -16384,
            -16384 if math.sin(j*omega) > 0 else 16256) for j in range(n)]


def reference(exe, samples, pal):
    data = "".join(f"{i} {q}\n" for i, q in samples)
    rows = subprocess.check_output([exe, str(int(pal))], input=data, text=True).splitlines()
    entries = [tuple(map(int, row.split())) for row in rows]
    if len(entries) != COUNT+5:
        raise AssertionError("Truncated C oracle")
    return [r[:3] for r in entries], [r[3] for r in entries[5:]]


def main():
    program = rb"""
#include "tone.h"
#include <stdio.h>
int main(int argc, char **argv) {
    tone_table t;
    if (argc != 2) return 1;
    tone_init(&t, argv[1][0] == '1');
    tone_sum past[SPAN] = {0};
    int slot = 0;
    for (int at = 0; ; at = (at + GROUP) % t.period) {
        int16_t i[GROUP], q[GROUP];
        for (int k = 0; k < GROUP; ++k)
            if (scanf("%hd%hd", &i[k], &q[k]) != 2) return k || ferror(stdin);
        tone_sum g = tone_four(i, q, &t, at);
        past[slot] = g;
        slot = (slot+1) % SPAN;
        tone_sum s = {0};
        for (int k = 0; k < SPAN; ++k) {
            s.r += past[k].r;
            s.s += past[k].s;
            s.power += past[k].power;
        }
        printf("%d %d %d %d\n", g.r, g.s, g.power, confidence(s));
    }
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "oracle"
        subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O3", "-I", HERE.parents[1],
                        "-x", "c", "-", "-lm", "-o", exe], input=program, check=True)
        for pal in (False, True):
            levels, runs = set(), []
            for samples in fixtures(pal):
                groups, expected = reference(exe, samples, pal)
                levels.update(expected)
                runs.append(check(groups, expected))
            if levels != set(range(0, 129, 8)) or len(set(runs)) != 1:
                raise AssertionError((levels, set(runs)))
            setup, body, size = runs[0]
            print(f"{'PAL' if pal else 'NTSC'}  {len(runs)*COUNT} windows match C, "
                  f"{len(levels)} levels, {setup} + {body} = {setup+body} packets "
                  f"per {COUNT} windows, {size} code bytes, {64*len(CONSTANTS)} table bytes")


if __name__ == "__main__":
    main()

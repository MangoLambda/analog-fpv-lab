# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise the five simulators together. Python bridges are deliberately untimed."""
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

from constants import STANDARDS, blend, encode, expand, fast, lag_sim, tone, window, cs

N = 1920
HERE = Path(__file__).resolve().parent
ORACLE = rb"""
#include "tone.h"
#include "ceva/lag_simd.h"
#include "blend.h"
#include <stdio.h>
int main(void) {
    int16_t i[1933], q[1933];
    int8_t lag[1920];
    uint8_t w[480];
    int pal, up, tip, d;
    tone_table t;
    if (scanf("%d%d%d",&pal,&up,&tip)!=3) return 1;
    for (int k=0;k<1933;k++)
        if (scanf("%hd%hd",i+k,q+k)!=2) return 1;
    tone_init(&t,pal);
    tone_weights(i+10,q+10,1920,&t,w);
    dual_lag_batch(i+10,q+10,1920,up,lag);
    for (int k=0;k<1920;k++) {
        if (scanf("%d",&d)!=1) return 1;
        printf("%d %d %d\n",lag[k],w[k/4],dual_increment(d,lag[k],w[k/4],tip,256)&255);
    }
    return ferror(stdout);
}
"""


def run(origin, kernel, buffers):
    code, _, end = kernel
    sim = cs.CevaSim(code, base_addr=origin, strict_timing=True)
    for addr, data in buffers.items():
        sim.load_bytes(addr, data)
    sim.run(stop_at={end})
    assert not sim.halted and not sim.hazards
    return sim


def pack(samples):
    return b"".join(struct.pack("<hh", *pair) for pair in samples)


def angles(iq, up, table):
    # IQ begins 13 samples before the piece. Product starts at -5.
    sim = run(fast.BASE, fast.build(up, False), {
        fast.INPUT: pack([(0, 0)]*5 + iq[13:N+11]), fast.TABLE: table})
    planes = [struct.unpack(f"<{N}h", sim.dump_bytes(p, 2*N)) for p in (fast.REAL, fast.IMAG)]
    pairs = list(zip(*planes))

    def lane(k):
        return (k//32)*32 + 2*(k%16) + k%32//16

    for k in range(5):
        a, b, c, d = iq[k+8:k+12]
        x, y = ((p+q)>>2 for p,q in zip(a,b))
        u, v = ((p+q)>>2 for p,q in zip(c,d))
        pairs[lane(k)] = lag_sim.normalized(x*u+y*v, x*v-y*u)
    out, _ = lag_sim.simulate(pairs)
    return [((out[lane(k)]+128) % 256)-128 for k in range(N)]


def confidence(iq, up, period, tables):
    # Four groups overlap history. Two more lie beyond the first 480.
    sim = run(tone.ORIGIN, tone.build(up, period), {
        tone.SIGNAL: pack([(0,0)]*13 + iq[13:N]), tone.COEFF: tables["tone"]})
    groups = [None]*485
    for k in range(480):
        j = 16*(k//16)+tone.ORDER[k%16]
        groups[j] = (*struct.unpack("<hh", sim.dump_bytes(tone.DOT+4*k, 4)),
                     sim.read_u32(tone.ENERGY+4*k))

    def group(start, at):
        r = s = power = 0
        for j, (x, y) in enumerate(iq[start:start+4]):
            a = math.tau*(49 if period == 256 else 63)*((at+j) % period)/period
            c, v = round(8192*math.cos(a)), round(8192*math.sin(a))
            x, y = x >> 4, y >> 4
            r += (x*c - y*v) >> 11
            s += (x*v + y*c) >> 11
            power += x*x + y*y
        return r, s, power

    for k in (0, 1, 2, 3, 480, 481):
        groups[k] = group(4*k, 4*k)
    groups[482:] = [(0, 0, 0)]*3
    buffers = {addr: struct.pack("<485i", *plane)
               for addr, plane in zip((window.REAL, window.IMAG, window.POWER), zip(*groups))}
    buffers[window.TABLE] = tables["window"]
    sim = run(window.ORIGIN, window.build(), buffers)
    weights = [sim.read_u32(window.WEIGHTS+4*j) for j in range(477)]
    # The last three outputs use the same 24 samples ending at centre n-1.
    groups = [group(N+10-24+j, j) for j in range(0, 24, 4)]
    r, s, power = map(sum, zip(*groups))
    mag = (((r+4)>>3)**2 + ((s+4)>>3)**2 + 128) >> 8
    p = (6*power+128) >> 8
    last = 8*max(0, min(16, (400*mag - 57*p)//(2*p))) if p else 0
    return weights + [last]*3


def check(exe, pal, up, seed):
    rng = random.Random(seed)
    period = STANDARDS[pal]
    tip = rng.randrange(33,52)
    tables = expand(encode(STANDARDS, False), STANDARDS, False, period, tip)
    assert tables["angle"] == lag_sim.DATA
    iq = []
    for j in range(-13, N):
        # Include gain switches, tone, random IQ, near-zero and clipped runs.
        gain = 7 - (up if j >= 0 else (up+1) % 4)
        a = -math.tau*(63 if pal else 49)*j/period
        amp = (0, 28, 96, 1, 40)[j//97 % 5]
        span = 2 if amp == 1 else 68
        iq.append(tuple(max(-128, min(127, round(amp*f(a)) + rng.randrange(-span,span))) << gain
                        for f in (math.cos, math.sin)))
    d = [rng.randrange(-128,128) for _ in range(N)]
    lag = angles(iq, up, tables["product"])
    w = [v for v in confidence(iq, up, period, tables) for _ in range(4)]
    sim = run(blend.ORIGIN, blend.build(), {
        blend.D: struct.pack("<1920h", *d), blend.LAG: struct.pack("<1920h", *lag),
        blend.W: struct.pack("<1920h", *w), blend.TABLE: tables["blend"]})
    result = sim.dump_bytes(blend.OUTPUT, N)
    data = f"{pal} {up} {tip}\n" + "".join(f"{x} {y}\n" for x,y in iq) + " ".join(map(str,d))
    rows = subprocess.check_output([exe], input=data, text=True).splitlines()
    assert len(rows) == N
    for k, row in enumerate(rows):
        idx = k//64*64 + 2*(k%32) + k%64//32
        actual = lag[k], w[k], result[idx]
        assert tuple(map(int,row.split())) == actual, (pal,up,k,row,actual)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions.")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "reference"
        subprocess.run([os.getenv("CC","cc"), "-std=c11", "-DDUAL_SCALAR", "-O3",
                        "-I", HERE.parent, "-x", "c", "-", "-lm", "-o", exe],
                       input=ORACLE, check=True)
        for pal in range(2):
            for up in range(4):
                check(exe, pal, up, 6315+4*pal+up)
    print(f"{8*N} lag, confidence and FM outputs matched C including changed gain and clamped ends.")

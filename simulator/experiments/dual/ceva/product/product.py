# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline cost of exact lag products and dynamic normalization on CEVA-XC."""
from pathlib import Path
import random
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from offline import ca, cs
from lag_sim import normalized

BASE, INPUT, REAL, IMAG, TABLE = 0x1000, 0x20000, 0x23000, 0x24000, 0x25000
N = 1920
STEPS = (16, 8, 4, 2, 1)
WORDS = [1, 0xffff0000, 0xffff, *(1 << (29-k) for k in STEPS)]
DATA = b"".join(struct.pack("<I", value)*16 for value in WORDS)


def emit_half(a, second):
    # Four overlapping rows of 16 complex IQ pairs. Each input is
    # divisible by 16, so the quarter-sums are exact multiples of 4.
    a.vlbf(0, "vps0")
    a.vmovi(-2, 1)
    a.mov32_r(TABLE + 3*64, 6)
    for k in (0, 2):
        a.pkt(ca.enc_vlddw(k, k, mode="s0"), ca.enc_vlddw(k+1, k+1, mode="s0", unit=1))
    a.vadd16(0, 1, 0)
    a.vadd16(2, 3, 1)
    a.vmovi(4, 2)
    a.vmovi(16, 3)
    a.vshiftw(0, 1, 0)
    a.vshiftw(1, 1, 1)
    a.vmovi(-16, 1)
    a.nop(1)
    # Product >> 16 and product >> 4 together cover every bit.
    a.vmpyxp_conj(1, 0, 2)
    a.vlbf(15, "vps0")
    a.vmpyxp_conj(1, 0, 3)
    a.vlddw(6, 10, mode="s0")
    a.nop(1)
    a.vshift(2, 3, 0)
    a.vand(2, 14, 1)
    a.vshiftw(3, 2, 3)
    a.vmovi(27, 3)
    a.vmovi(1, 2)
    a.vand(3, 15, 5)
    a.vshift(3, 1, 6, logical=True)
    a.vmovi(STEPS[0], 1)
    a.vxor(0, 5, 0)
    a.vxor(1, 6, 1)
    a.vshift(0, 0, 2)
    a.vshift(1, 0, 3)
    a.nop(1)
    a.vxor(0, 2, 0)
    a.vxor(1, 3, 1)
    # Preserve the CLZ floor for the special case of two zero products.
    a.vsub32(0, 13, 5)
    a.vsub32(1, 13, 6)
    a.vshift(0, 2, 0)
    a.vshift(1, 2, 1)
    a.vand(5, 6, 4)
    a.vadd32(0, 13, 0)
    a.vadd32(1, 13, 1)
    a.vshift(4, 0, 4)
    # Shift the two half-cell magnitudes together until the leading
    # bit reaches position 28. Bits 28 through 16 feed the angle body.
    for next_shift in (*STEPS[1:], -16):
        a.vsub32(0, 10, 5)
        a.vsub32(1, 10, 6)
        a.vshift(0, 1, 7)
        a.vshift(1, 1, 8)
        a.vand(5, 6, 9)
        a.vxor(0, 7, 7)
        a.vxor(1, 8, 8)
        a.vshift(9, 0, 9)
        a.vmovi(next_shift, 1)
        if next_shift > 0:
            a.vlddw(6, 10, mode="s0")
        else:
            a.vshift(4, 3, 4)
        a.vand(7, 9, 7)
        a.vand(8, 9, 8)
        a.nop(1)
        a.vxor(0, 7, 0)
        a.vxor(1, 8, 1)
    a.vadd32(0, 4, 0)
    a.vadd32(1, 4, 1)
    a.nop(1)
    a.vxor(0, 2, 0)
    a.vxor(1, 3, 1)
    if not second:
        a.vshift(0, 1, 11, logical=True)
        a.vshift(1, 1, 12, logical=True)
    else:
        a.vand(0, 14, 0)
        a.vand(1, 14, 1)
        a.nop(1)
        a.vxor(0, 11, 0)
        a.vxor(1, 12, 1)


def build():
    a = ca.CevaAsm(BASE)
    a.vec_init()
    a.mov32_d(N//32-1, 3)
    for j in range(4):
        a.mov32_r(INPUT+4*j, j)
    a.mov32_r(REAL, 4)
    a.mov32_r(IMAG, 5)
    a.mov32_r(TABLE, 6)
    a.mov32_r(64, "s0")
    a.vmovi(-31, 0)
    a.mov_lci0(3)
    for j in range(13, 16):
        a.vlddw(6, j, mode="s0")
    a.nop(4)
    a.bkrep("last")
    body = a.pc
    emit_half(a, False)
    emit_half(a, True)
    a.vstdw(0, 4, mode="s0")
    a.label("last")
    a.vstdw(1, 5, mode="s0")
    a.nop(2)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    return code, body, end


def reference(iq):
    for n in range(N):
        x, y = ((a+b)//4 for a,b in zip(iq[n], iq[n+1]))
        u, v = ((a+b)//4 for a,b in zip(iq[n+2], iq[n+3]))
        yield x*u+y*v, x*v-y*u


def check(test, iq):
    code, body, end = test
    sim = cs.CevaSim(code, base_addr=BASE, strict_timing=True)
    sim.load_bytes(TABLE, DATA)
    sim.load_bytes(INPUT, b"".join(struct.pack("<hh", *z) for z in iq))
    setup = sim.run(stop_at={body})
    total = sim.run(start_addr=body, stop_at={end})
    assert not sim.halted and not sim.hazards
    assert sim.sc[:6] == [INPUT+4*(N+j) for j in range(4)] + [REAL+2*N, IMAG+2*N]
    planes = [struct.unpack(f"<{N}h", sim.dump_bytes(p, 2*N)) for p in (REAL,IMAG)]
    for k, z in enumerate(reference(iq)):
        pair = normalized(*z)
        j = k//32*32 + (k%16)*2 + (k%32)//16
        result = (planes[0][j], planes[1][j])
        if pair != result:
            raise AssertionError((k, pair, result, iq[k:k+4]))
    return setup, total-setup, end-BASE


def cases():
    rng = random.Random(1029)
    for gain in range(4):
        for lo, hi in ((-128, 128), (-2, 3), (-128, -127)):
            yield [(rng.randrange(lo, hi) << (7-gain), rng.randrange(lo, hi) << (7-gain))
                   for _ in range(N+3)]
        rails = (-128, 127, 0, 1, -1)
        yield [(rng.choice(rails) << (7-gain), rng.choice(rails) << (7-gain)) for _ in range(N+3)]
    yield [(rng.randrange(-128,128) << (7-(j%4)), rng.randrange(-128,128) << (7-(j%4)))
           for j in range(N+3)]


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions.")
    test = build()
    counts = [check(test, iq) for iq in cases()]
    assert len(set(counts)) == 1
    assert counts[0] == (27, 15180, 1290)
    print(len(counts)*N, "normalized pairs verified. Setup, body packets, code bytes", counts[0])

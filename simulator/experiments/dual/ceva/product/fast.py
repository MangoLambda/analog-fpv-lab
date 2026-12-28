# SPDX-License-Identifier: AGPL-3.0-or-later
"""Constant gain lag products, with one or two fixed scales."""
from product import ca, cs, BASE, INPUT, N, REAL, IMAG, TABLE
import random
import struct
import sys


def planes(a, src, dst):
    # Zip the two halves into 32 lanes in order 0,16,1,17,...,15,31.
    a.vand(src, 14, dst)
    a.vshift(src+1, 3, 6)
    a.vshift(src, 2, dst+1, logical=True)
    a.vand(src+1, 15, 7)
    a.vxor(dst, 6, dst)
    a.nop(1)
    a.vxor(dst+1, 7, dst+1)


def build(up, fine):
    a = ca.CevaAsm(BASE)
    a.vec_init()
    a.vlbf(15, "vps0")
    a.vlbf(3, "vmsn0")
    a.mov32_d(N//32-1, 3)
    for j in range(4):
        a.mov32_r(INPUT+4*j, j)
    a.mov32_r(REAL, 4)
    a.mov32_r(IMAG, 5)
    a.mov32_r(TABLE, 6)
    a.mov32_r(64, "s0")
    a.vmovi(up-7, 0)
    a.vmovi(-16, 2)
    a.vmovi(16, 3)
    a.mov_lci0(3)
    for j in range(13, 16):
        a.vlddw(6, j, mode="s0")
    a.nop(4)
    a.bkrep("last")
    body = a.pc
    if fine:
        a.vmovi(2, 1)
    for k in range(0, 8, 2):
        r = k % 4
        a.pkt(ca.enc_vlddw(r, k, mode="s0"), ca.enc_vlddw(r+1, k+1, mode="s0", unit=1))
    for k in range(0, 8, 2):
        a.vadd16(k, k+1, k)
    for k in range(0, 8, 2):
        a.vshiftw(k, 0, k)
    if fine:
        a.pkt(ca.enc_va_vmpyxp_conj(2, 0, 8), ca.enc_vb_vshiftw(0, 1, 0))
        a.vshiftw(2, 1, 2)
        a.pkt(ca.enc_va_vmpyxp_conj(6, 4, 9), ca.enc_vb_vshiftw(4, 1, 4))
        a.vshiftw(6, 1, 6)
        a.vmpyxp_conj(2, 0, 10)
        a.vmovi(-15, 1)
        a.vmpyxp_conj(6, 4, 11)
    else:
        a.vmpyxp_conj(2, 0, 8)
        a.nop(1)
        a.vmpyxp_conj(6, 4, 9)
        a.nop(4)
    planes(a, 8, 0)
    if fine:
        planes(a, 10, 2)
        for k in range(2):
            a.vshiftw(k, 1, 4+k)
        a.vxor(0, 2, 2)
        for k in range(2):
            a.vxor(k, 4+k, 4+k)
        a.vxor(1, 3, 3)
        for k in range(2):
            a.vsub16(4+k, 13, 4+k)
        a.nop(2)
        a.vand(4, 5, 4)
        a.nop(2)
        a.vshiftw(4, 1, 4)
        a.nop(2)
        a.vand(2, 4, 2)
        a.vand(3, 4, 3)
        a.nop(1)
        a.vxor(0, 2, 0)
        a.vxor(1, 3, 1)
    a.vstdw(0, 4, mode="s0")
    a.label("last")
    a.vstdw(1, 5, mode="s0")
    a.nop(2)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    return code, body, end


def check(test, iq, up, fine):
    code, body, end = test
    sim = cs.CevaSim(code, base_addr=BASE, strict_timing=True)
    sim.load_bytes(TABLE, b"".join(struct.pack("<I", word)*16 for word in (0x01000100,0xffff,0xffff0000)))
    sim.load_bytes(INPUT, b"".join(struct.pack("<hh", i << (7-up), q << (7-up)) for i,q in iq))
    setup = sim.run(stop_at={body})
    total = sim.run(start_addr=body, stop_at={end})
    assert not sim.halted and not sim.hazards
    assert sim.sc[:6] == [INPUT+4*(N+j) for j in range(4)] + [REAL+2*N, IMAG+2*N]
    values = [struct.unpack(f"<{N}h", sim.dump_bytes(p, 2*N)) for p in (REAL,IMAG)]
    for k in range(N):
        x, y = (a+b for a,b in zip(iq[k], iq[k+1]))
        u, v = (a+b for a,b in zip(iq[k+2], iq[k+3]))
        r, s = x*u+y*v, x*v-y*u
        h, g = r >> 4, s >> 4
        pair = (r,s) if fine and -256 <= h < 256 and -256 <= g < 256 else (h,g)
        j = k//32*32 + (k%16)*2 + (k%32)//16
        result = (values[0][j], values[1][j])
        if pair != result:
            raise AssertionError((k, pair, result, iq[k:k+4]))
    return setup, total-setup, end-BASE


def cases():
    rng = random.Random(10098)
    for lo,hi in ((-128,128), (-2,3), (-128,-127), (-33,34)):
        yield [(rng.randrange(lo, hi), rng.randrange(lo, hi)) for _ in range(N+3)]
    rails = (-128, 127, 0, 1, -1, 32, -32, 64)
    yield [(rng.choice(rails), rng.choice(rails)) for _ in range(N+3)]


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions.")
    for fine in (False, True):
        counts = [check(build(up, fine), iq, up, fine) for iq in cases() for up in range(4)]
        assert len(set(counts)) == 1
        assert counts[0] == ((31, 3540, 410) if fine else (31, 1800, 280))
        print(len(counts)*N, "scaled pairs verified. Fine, setup, body packets, code bytes", fine, counts[0])

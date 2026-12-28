# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline CEVA-XC blend of the corrected FM increment and the lag estimate."""
from pathlib import Path
import random
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from offline import ca, cs

ORIGIN = 0x1000
D, LAG, W, OUTPUT, TABLE = 0x20000, 0x21000, 0x22000, 0x23000, 0x24000
N = 1920


def constants(tip):
    def both(v):
        return (v & 65535) * 65537
    # Real factors for complex multiplications have the high half cleared.
    values = (22 << 10, 5 << 10, 128, 65535, both(32*tip), both(2-4*tip),
              both(255), both(0xff00))
    return b"".join(struct.pack("<I", v)*16 for v in values)


def build():
    a = ca.CevaAsm(ORIGIN)
    a.vec_init()
    a.vlbf(9, "vps0")  # complex products shift right 10
    a.vlbf(3, "vmsn0")
    a.mov32_d(N//64-1, 3)
    a.mov32_r(64, "s0")
    for reg, addr in enumerate((D, LAG, W, OUTPUT, TABLE)):
        a.mov32_r(addr, reg)
    a.vmovi(-2, 0)
    a.vmovi(6, 1)
    for reg in range(6, 14):
        a.vlddw(4, reg, mode="s0")
    a.mov_lci0(3)
    a.nop(4)
    a.bkrep("last")
    body = a.pc
    # Two halves each hold 32 adjacent signed samples. A weight is
    # shared across four samples, hence each adjacent pair uses one factor.
    for k in range(2):
        a.pkt(ca.enc_vlddw(0, k, mode="s0"), ca.enc_vlddw(2, 4+k, mode="s0", unit=1))
    for k in range(2):
        a.pkt(ca.enc_va_vmpyxp_conj(k, 6, k),
              ca.enc_vb_alu("vsub16", 8, 4+k, 4+k), ca.enc_vlddw(1, 2+k, mode="s0"))
    a.vmpyxp_conj(2, 7, 2)
    a.pkt(ca.enc_va_vmpyxp_conj(3, 7, 3), ca.enc_vb_alu("vand", 9, 4, 4))
    a.vand(9, 5, 5)
    a.vadd16(10, 0, 0)
    a.vadd16(10, 1, 1)
    a.nop(1)
    a.vadd16(0, 2, 0)
    a.vadd16(1, 3, 1)
    a.nop(1)
    a.vmpyxp_conj(0, 4, 0)
    a.vmpyxp_conj(1, 5, 1)
    a.nop(3)
    a.vadd16(11, 0, 0)
    a.vadd16(11, 1, 1)
    a.nop(1)
    # Take bits 2..9 of each halfword, packing the second half in odd bytes.
    a.vshiftw(0, 0, 0)
    a.vshiftw(1, 1, 1)
    a.nop(1)
    a.vand(12, 0, 0)
    a.vand(13, 1, 1)
    a.nop(2)
    a.vxor(0, 1, 0)
    a.label("last")
    a.vstdw(0, 3, mode="s0")
    a.nop(2)
    end = a.pc
    a.halt()
    _, code = a.finalize()
    return code, body, end


def scalar(d, lag, w, tip):
    delta = (128-w)*(lag-2*d)*10 - w*(tip+d)*64
    return (d + ((256*delta + (1 << 20)) >> 21)) & 255


def check(inputs, tip):
    if any(inputs[i][2] != inputs[(i//4)*4][2] for i in range(N)):
        raise ValueError("Confidence must be constant within each aligned group of four")
    code, body, end = build()
    sim = cs.CevaSim(code, base_addr=ORIGIN, strict_timing=True)
    sim.load_bytes(TABLE, constants(tip))
    for addr, data in zip((D, LAG, W), zip(*inputs)):
        sim.load_bytes(addr, struct.pack(f"<{N}h", *data))
    init = sim.run(stop_at={body})
    total = sim.run(start_addr=body, stop_at={end})
    if sim.halted or sim.hazards or sim.sc[:5] != [D+2*N, LAG+2*N, W+2*N, OUTPUT+N, TABLE+512]:
        raise AssertionError("Unexpected simulator state or memory span")
    result = sim.dump_bytes(OUTPUT, N)
    for k, (d, lag, w) in enumerate(inputs):
        at = (k//64)*64 + 2*(k%32) + (k%64)//32
        expect = scalar(d, lag, w, tip)
        if result[at] != expect:
            raise AssertionError((tip, k, d, lag, w, result[at], expect))
    return init, total-init, end-ORIGIN


def cases():
    # Cover every signed-byte pair at least once. Cycle through all 129
    # integral weights in each batch with the detector's four-sample hold.
    for j in range((256*256 + N-1)//N):
        points = [((n & 255)-128, ((n >> 8) & 255)-128, (n//4) % 129)
                  for n in range(j*N, (j+1)*N)]
        yield points, 33+j%19
    rng = random.Random(494)
    for tip in range(33, 52):
        points = []
        for j in range(N//4):
            w = j % 129
            if j < 129:
                points.extend((d, lag, w) for d in (-128, 127) for lag in (-128, 127))
            else:
                points.extend((rng.randrange(-128, 128), rng.randrange(-128, 128), w)
                              for _ in range(4))
        yield points, tip


def main():
    runs = [check(points, tip) for points, tip in cases()]
    if len(set(runs)) != 1:
        raise AssertionError("Unexpected timing variation")
    init, loop, size = runs[0]
    print(f"{len(runs)*N} increments match the full-strength scalar formula, "
          f"{init} setup + {loop} loop = {init+loop} packets per {N}, "
          f"{size} code bytes, {len(constants(33))} constant bytes")


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lossless initializer storage experiment. Run python3 -B constants.py.

The format is fixed by the selected product path and standards. Each
combination stores 36 shared literal bytes, 2 fast or 5 exact product bytes
and 130 NTSC / 162 PAL / 258 dual-standard oscillator bytes. The 17 common
quarter-wave points are stored once. The selected tip is a runtime input.
Expansion needs integer indexing, sign changes, shifts and replication.

For single/two-scale products, active tables still occupy 2,688 NTSC or
2,944 PAL bytes. Exact products need 3,008 or 3,264. These are the sum of
the five isolated tables, with one standard and one tip active. Emitted
instruction spans before halt and padding are 1,954 single, 2,084 two-scale
and 2,964 exact bytes. They exclude any expansion code, dispatch, alignment,
shared scratch, I/O and transfer logic. This only reduces serialized table
storage. The script expands in Python, checks the exact byte streams sent
to the strict simulator and measures no device memory or timing.
"""
import math
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "product"))
import fast
import product
import lag_sim
from blend import blend
from tone import tone
from window import window
from offline import ca, cs

STANDARDS = (256, 320)


def encode(periods, exact):
    # One copy per literal. The angle rounding constant 128 also serves
    # the window and blend. The window mask serves every product path.
    common = (*lag_sim.CONSTANTS, 4, 65535, 127, 1, 16, 0, 22 << 10, 5 << 10, 255, 0xff00)
    data = struct.pack("<18H", *common)
    data += bytes(29-k for k in product.STEPS) if exact else struct.pack("<H", 256)
    for n in periods:
        wave = [round(8192 * math.sin(math.tau*j/n)) for j in range(n//4+1)
                if not (n == 320 and 256 in periods and j % 5 == 0)]
        data += struct.pack(f"<{len(wave)}H", *wave)
    return data


def vectors(words):
    return b"".join(struct.pack("<I", word)*16 for word in words)


def both(x):
    return (x & 65535)*65537


def expand(data, periods, exact, active, tip):
    words = struct.unpack_from("<18H", data)
    four, mask, limit, one, step, zero, d, lag, lo, hi = words[8:]
    rounding = words[7]
    if exact:
        products = (one, mask << 16, mask, *(1 << k for k in data[36:41]))
        pos = 41
    else:
        products = (both(struct.unpack_from("<H", data, 36)[0]), mask, mask << 16)
        pos = 38

    # Generate one active table in the same 4-by-16 transpose as the kernel.
    def sine(k):
        half = active//2
        sign = -1 if k % active >= half else 1
        j = min(k % half, half - k % half)
        if active == 320 and 256 in periods:
            j = 4*(j//5) if j % 5 == 0 else 65 + j - 1 - j//5
        return sign * struct.unpack_from("<H", data, pos+2*j)[0]

    table = bytearray()
    turns = 49 if active == 256 else 63
    for base in range(0, active, 64):
        for offset in range(4):
            for lane in range(16):
                k = turns*(base + 16*(lane % 4) + 4*(lane//4) + offset)
                table.extend(struct.pack("<hh", sine(k+active//4), sine(k)))
    return {
        "product": vectors(products),
        "angle": vectors(map(both, words[:8])),
        "tone": bytes(table),
        "window": vectors((four, mask, rounding, limit, one, step, zero)),
        "blend": vectors((d, lag, rounding, mask, both(32*tip), both(2-4*tip), both(lo), both(hi))),
    }


def original(addr, check, *args):
    """Read the kernel's actual coefficient payload before its first instruction."""
    class Captured(Exception):
        pass

    def capture(sim, dest, data):
        if dest == addr:
            raise Captured(bytes(data))

    with patch.object(cs.CevaSim, "load_bytes", capture):
        try:
            check(*args)
        except Captured as result:
            return result.args[0]
    raise AssertionError("Kernel did not load the expected table")


def main():
    waves = {n: original(tone.COEFF, tone.check, None, [(0, 0)]*tone.N, n == 320, 0)
             for n in STANDARDS}
    window_table = original(window.TABLE, window.check, [], [])
    a = ca.CevaAsm(lag_sim.ORIGIN)
    a.vec_init()
    start = a.pc
    lag_sim.prime(a)
    lag_sim.emit(a)
    common_code = a.pc-start + sum(b[2] - origin for b, origin in (
        (tone.build(0, 256), tone.ORIGIN), (window.build(), window.ORIGIN),
        (blend.build(), blend.ORIGIN)))
    for path in ("single", "two-scale", "exact"):
        exact = path == "exact"
        if exact:
            code = product.build()
            products = product.DATA
        else:
            fine = path == "two-scale"
            code = fast.build(0, fine)
            products = original(fast.TABLE, fast.check, code, [], 0, fine)
        instructions = common_code + code[2] - product.BASE
        for periods in ((256,), (320,), STANDARDS):
            packed = encode(periods, exact)
            sizes = []
            for n in periods:
                for tip in range(33, 52):
                    expected = dict(product=products, angle=lag_sim.DATA, tone=waves[n],
                                    window=window_table, blend=blend.constants(tip))
                    if expand(packed, periods, exact, n, tip) != expected:
                        raise AssertionError((path, periods, n, tip))
                sizes.append(sum(map(len, expected.values())))
            print(path, periods, "code", instructions, "packed", len(packed), "expanded", sizes)


if __name__ == "__main__":
    main()

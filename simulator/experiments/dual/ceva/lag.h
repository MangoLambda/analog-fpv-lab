// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>

/* Signed CORDIC inputs, at most 8192 in magnitude per component. */
static inline uint8_t dual_lag_turn(int i, int q) {
    const int sx = i >> 31, sy = q >> 31;
    const int a = i ^ sx, b = q ^ sy;
    /* Magnitude stays below 19100 after the gain of all rotations.
     * The initial turn is 45 degrees, then atan(2^-k) in Q16 turns. */
    int x = a + b, y = b - a, angle = 8192;
    static const int16_t step[] = {4836, 2555, 1297, 651, 326, 163};
    for (int k = 1; k <= 6; ++k) {
        const int neg = y >> 31, old = x;
        x += ((y >> k) ^ neg) - neg;
        y -= ((old >> k) ^ neg) - neg;
        angle += (step[k-1] ^ neg) - neg;
    }
    const int flip = sx ^ sy;
    return (uint8_t)((((angle ^ flip) - flip) + (sx & 32768) + 128) >> 8);
}

/* Model the optional 32-lane lag-angle kernel. Inputs to this function
 * are the signed dot and cross products, before narrowing. Fold about
 * the half-cell origin used by the upstream angle table. Only the sign
 * and 13 magnitude bits of each component are needed after scaling. */
static inline uint8_t dual_lag_phase(int32_t i, int32_t q) {
    const int32_t sx = i >> 31, sy = q >> 31;
    const uint32_t u = (uint32_t)(i ^ sx), v = (uint32_t)(q ^ sy);
    const unsigned shift = (unsigned)__builtin_clz(u | v | 1u);
    const uint32_t half = 1u << (shift - 1);
    const int a = (int)(((u << shift) | half) >> 19);
    const int b = (int)(((v << shift) | half) >> 19);
    return dual_lag_turn(a ^ sx, b ^ sy);
}

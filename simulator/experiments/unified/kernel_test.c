// SPDX-License-Identifier: AGPL-3.0-or-later
/* Check packed SIMD and scalar tails against a direct complex dot product. */
#include <assert.h>
#include <complex.h>
#include <math.h>
#include <stdint.h>
#include "unified.c"

static void check(int n, int stride, int up) {
    enum { SCALE = 1024 };
    const cf w[2][4] = {{1, -.25f + .5f*I, .75f - .25f*I, .5f + 1.f/SCALE},
                        {.5f*I, .25f, -.125f*I, -.25f + .25f*I}};
    uint32_t in[(2016+DELAY)*4], seed = 17;
    uint32_t *iq = in + DELAY*stride;
    for (int k = 0; k < (n+DELAY)*stride; ++k)
        in[k] = seed = seed*1664525u + 1013904223u;
    for (int k = 0; k < stride; ++k) {
        iq[k] = 0x7f7f7f7fu;
        if (n > 1) iq[stride+k] = 0x80808080u;
    }
    int dc = 1 + stride/2, shift = 13 - up;
    packed_tap a = pack_tap(w[0], SCALE, dc), b = pack_tap(w[1], SCALE, dc);
    uint8_t dst[4034], changed[4034];
    memset(dst, 0x55, sizeof dst);
    emit(&a, &b, iq, in, n, stride, up, dst);
    assert(dst[2*n] == 0x55 && dst[2*n+1] == 0x55);
    for (int k = 0; k < n; ++k) {
        cf sum = 0, offset = 0;
        for (int t = 0; t < 2; ++t) {
            const uint32_t *p = iq + (k - t*DELAY)*stride;
            for (int arm = 0; arm < 4; ++arm) {
                uint32_t x = p[arm/2];
                if (stride == 4) x = cp_shadd8(x, p[arm/2+2]);
                x >>= (arm % 2)*16;
                cf coeff = conjf(w[t][arm])*SCALE;
                sum += coeff*((int8_t)x + I*(int8_t)(x>>8));
                offset += coeff*(1 + I)*dc;
            }
        }
        for (int c = 0; c < 2; ++c) {
            int z = (int)(c ? cimagf(sum) : crealf(sum));
            z += (int)(c ? cimagf(offset) : crealf(offset))/4;
            z = (z + (1 << (shift-1))) >> shift;
            assert((int8_t)dst[2*k+c] == (z < -128 ? -128 : z > 127 ? 127 : z));
        }
    }
    if (n > 1 && up == 3) {
        assert((int8_t)dst[0] == 127 && (int8_t)dst[2] == -128);
    }
    /* Frozen coefficients must isolate the prefix even across SIMD pairs. */
    int cut = (n/2) | 1;
    for (int k = cut*stride; k < n*stride; ++k) iq[k] = ~iq[k];
    emit(&a, &b, iq, in, n, stride, up, changed);
    assert(!memcmp(dst, changed, 2*cut));
}

static void short_tail(void) {
    cp_mrc4_t base = {0};
    uint32_t x[2] = {0};
    uint8_t iq[2] = {45, 12}, phase = 250;
    array_reset(0, 10);
    rx.stride = 2;
    rx.age = 400;
    fm_guard.rotation = 17;
    assert(!array_process(&base, x, 1, 2, 2, 0, iq, 1));
    assert(!array_phase(iq, &phase, 1, 1));
    assert(rx.stride == 0 && rx.age == 400 && phase == 11);
    assert(!array_metrics() && iq[0] == 45 && iq[1] == 12);
    array_reset(0, 10);
    assert(fm_guard.rotation == 0 && !rx.age);
}

int main(void) {
    short_tail();
    const int lengths[] = {1, 2, 3, 17, 2015, 2016};
    for (int stride = 2; stride <= 4; stride += 2)
        for (int up = 0; up < 4; ++up)
            for (size_t i = 0; i < sizeof lengths/sizeof *lengths; ++i)
                check(lengths[i], stride, up);
    return 0;
}

// SPDX-License-Identifier: AGPL-3.0-or-later
#include <assert.h>
#include "rescue.c"

/* Feed the same power to all arms. A common phase rotation must not
 * affect the sign of the pooled differential observation. */
static void differential(int stride, int direction) {
    uint32_t iq[4*32] = {0};
    array_reset(0, 20);
    for (int j = 0; j < 32; ++j) {
        for (int a = 0; a < 4; ++a) {
            double angle = direction*1.2*j + a*.8;
            uint32_t x = (uint8_t)lrint(50*cos(angle));
            uint32_t y = (uint8_t)lrint(50*sin(angle));
            for (int k = 0; k < stride; k += 2)
                iq[j*stride+k+a/2] |= (x | (y<<8)) << (16*(a&1));
        }
    }
    arm_evidence(iq, 31, stride, 0);
    for (int j = 0; j < 2; ++j)
        assert(direction < 0 ? fm.arms[j] > .99f : fm.arms[j] < .2f);
}

static void phase_tail(int n) {
    static uint8_t lut[IQP_LUT_SIZE], mixed[2*IQP_SMALL_N], out[IQP_SMALL_N+1];
    static iqlp_t lp;
    iqp_build_phase_lut(lut);
    array_reset(1, 10);
    iqlp_reset(&lp);
    for (int j = 0; j < n; ++j) {
        iqlp_i(&lp)[j] = (j&1) ? -32768 : 32767;
        iqlp_q(&lp)[j] = (j&2) ? -32768 : 32767;
    }
    fm.mix = 256;
    fm.tip = 45;
    out[n] = 137;
    assert(array_filter(&lp, n, lut, out));
    assert(array_phase(mixed, out, n, 1));
    assert(out[n] == 137);
    uint8_t last = out[n-1], before = fm.previous;
    fm.mix = 0;
    out[0] = before+7;
    out[1] = before-6;
    assert(!array_phase(mixed, out, 2, 1));
    assert((int8_t)(out[0]-last) == 7 && (int8_t)(out[1]-out[0]) == -13);
    array_reset(1, 10);
    assert(!fm.rotation && !fm.mix && !array_flags() && !array_metrics());
}

static void row_boundaries(void) {
    static field_t one, split;
    static uint8_t source[FIELD_H][FIELD_W];
    for (int j = 0; j < 5; ++j)
        for (int k = 0; k < FIELD_W; ++k) source[j][k] = (uint8_t)(37*j+11*k+k%3);
    for (int deep = 0; deep <= 1; ++deep) {
        memset(&one, 0, sizeof one);
        memcpy(one.y, source, sizeof source);
        split = one;
        rescue_weak(&one, source, 0, 5, 1.f, deep);
        rescue_weak(&split, source, 0, 2, 1.f, deep);
        memset(split.y[1], 0, FIELD_W); /* mock a previous temporal hold */
        rescue_weak(&split, source, 2, 5, 1.f, deep);
        assert(!memcmp(one.y[2], split.y[2], 3*FIELD_W));
        assert(!memcmp(one.y[5], source[5], FIELD_W));
    }
}

int main(void) {
    for (int stride = 2; stride <= 4; stride += 2) {
        differential(stride, -1);
        differential(stride, 1);
    }
    phase_tail(128);
    phase_tail(129);
    phase_tail(IQP_SMALL_N-1);
    phase_tail(IQP_SMALL_N);
    row_boundaries();
    return 0;
}

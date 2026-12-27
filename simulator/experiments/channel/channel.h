// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "../../../mod/view/phase16.h"

/* The original and reduced-bandwidth kernels both output the sample
 * centred three samples ago. Preserve history through every mode change. */
static inline int32_t channel_dot(const int16_t *x, const int c[4]) {
    int sum = x[0]*c[0];
    for (int j = 1; j <= 3; ++j) sum += (x[-j]+x[j])*c[j];
    return (sum + 8192) >> 14;
}

static int channel_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw, float mix) {
    if (mix <= 0) return 0;
    /* Q14 windowed low passes, unity DC gain. Full mix puts a zero near
     * Nyquist. The conventional phase LUT and I/Q scale are unchanged. */
    int c[4];
    c[1] = (int)(2856 + 1240*mix);
    c[2] = (int)(-1378 + 559*mix);
    c[3] = (int)(329 - 329*mix);
    c[0] = 16384 - 2*(c[1] + c[2] + c[3]);
    iqlp_begin(lp);
    const int16_t *i = iqlp_i(lp)-3, *q = iqlp_q(lp)-3;
    for (int k = 0; k < n; ++k)
        raw[k] = phase_of(channel_dot(i+k,c), channel_dot(q+k,c), lut);
    iqlp_kept(lp, n);
    return 1;
}

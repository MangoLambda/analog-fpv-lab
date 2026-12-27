// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "../covmrc/stability.h"
#include "channel.h"

static stability track;
static float mix;

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal; (void)bandwidth_mhz;
    track = (stability){0};
    mix = 0;
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    (void)iq; (void)n; (void)stride; (void)dc; (void)up; (void)mixed;
    mix = stable(&track, base) && base->have && base->snr < 2048 ? strength : 0;
    return 0;
}

int array_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw) {
    return channel_filter(lp, n, lut, raw, mix);
}

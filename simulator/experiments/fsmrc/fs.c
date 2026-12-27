// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "taps.h"
#include "../covmrc/stability.h"

static stability track;

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
    track = (stability){0};
    fs_reset();
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    if (!stable(&track, base)) {
        fs_reset();
        return 0;
    }
    return fs_process(base, iq, n, stride, dc, up, mixed, strength);
}

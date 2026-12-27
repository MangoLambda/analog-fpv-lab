// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "../covmrc/spatial.h"

static stability track;
static unsigned suspect, age;

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal; (void)bandwidth_mhz;
    track = (stability){0};
    suspect = age = 0;
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    if (!stable(&track,base) || base->burst || !base->have || base->how != CP_W_SMOOTH) {
        age = 0;
        return 0;
    }
    unsigned bad = 0, next = 0;
    for (unsigned j = 1; j < 4; ++j)
        if (base->N[j] > base->N[bad]) bad = j;
    for (unsigned j = 0; j < 4; ++j)
        if (j != bad && base->N[j] > next) next = base->N[j];
    if (bad != suspect || base->N[bad] < 1.85f * next) {
        suspect = bad;
        age = 0;
        return 0;
    }
    if (age < 24) { ++age; return 0; }
    cf w[4];
    for (unsigned j = 0; j < 4; ++j)
        w[j] = j == bad ? 0 : base->W[2*j] - I*base->W[2*j+1];
    return apply_weights(base,w,strength,iq,n,stride,dc,up,mixed);
}

// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "equalizer.h"

static stability coherence;
static wf_state state;

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
    state = (wf_state){0};
    coherence = (stability){0};
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    if (!(strength > 0) || !stable(&coherence, base)) {
        state = (wf_state){0};
        return 0;
    }
    return wf_process(&state, base, iq, n, stride, dc, up, mixed, strength);
}

// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "tracker.h"

static tr_state state;
void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
    state = (tr_state){0};
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    return tr_process(&state, base, iq, n, stride, dc, up, mixed, strength);
}

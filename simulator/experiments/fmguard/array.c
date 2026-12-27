// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "guard.h"

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
    fm_guard_reset();
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    (void)base;
    (void)iq;
    (void)n;
    (void)stride;
    (void)dc;
    (void)up;
    (void)mixed;
    (void)strength;
    return 0;
}

int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    return fm_guard_process(mixed, phase, n, strength);
}

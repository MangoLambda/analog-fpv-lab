// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "restore.h"

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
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

void array_rows(field_t *field, int first, int end, const uint8_t *phase, int n, float strength) {
    restore_rows(field, first, end, phase, n, strength);
}

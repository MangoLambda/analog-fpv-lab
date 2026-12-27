// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "engine.h"

uint32_t array_metrics(void) { return unified_metrics(); }

void array_reset(int pal, int bandwidth_mhz) { unified_reset(pal, bandwidth_mhz); }

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    return unified_process(base, iq, n, stride, dc, up, mixed, strength);
}

int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    return unified_phase(mixed, phase, n, strength);
}

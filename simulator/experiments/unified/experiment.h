// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>
#include "../../../mod/hook/cp_mrc4.h"
#define LAB_ARRAY_METRICS 1
#define LAB_PHASE_REPAIR 1
int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength);
uint32_t array_metrics(void);
void array_reset(int pal, int bandwidth_mhz);
int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength);

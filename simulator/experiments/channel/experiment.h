// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>
#include "../../../mod/hook/cp_mrc4.h"

void array_reset(int pal, int bandwidth_mhz);
int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength);
#include "../../../mod/view/iqlp.h"
#define LAB_CHANNEL_FILTER 1
int array_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw);

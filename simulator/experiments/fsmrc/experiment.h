// SPDX-License-Identifier: AGPL-3.0-or-later
#ifndef LAB_FSMRC_H
#define LAB_FSMRC_H
#include <stdint.h>
#include "../../../mod/hook/cp_mrc4.h"

void array_reset(int pal, int bandwidth_mhz);
int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc, int up,
                  uint8_t *mixed, float strength);
#endif

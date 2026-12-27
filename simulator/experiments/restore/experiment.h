// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>
#include "../../../mod/hook/cp_mrc4.h"
#include "../../../mod/view/picture.h"

#define LAB_RF_ROWS 1
void array_reset(int pal, int bandwidth_mhz);
int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength);
void array_rows(field_t *field, int first, int end, const uint8_t *phase, int n, float strength);

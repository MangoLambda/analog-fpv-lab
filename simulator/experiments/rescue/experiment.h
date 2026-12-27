// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "../unified/experiment.h"
#include "../../../mod/view/iqlp.h"
#define LAB_CHANNEL_FILTER 1
int array_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw);

#include "../../../mod/view/picture.h"
#include "../../../mod/view/fm_cvbs_demod.h"
#define LAB_RF_STATE 1
#define LAB_RF_ROWS 1
uint8_t array_flags(void);
void array_sync(fm_cvbs_demod_t *d, int ends, uint8_t flags);
void array_rows_state(field_t *f, const uint8_t lines[][FIELD_W],
                      int first, int end, uint8_t flags, float strength);

// SPDX-License-Identifier: AGPL-3.0-or-later
#ifndef SIM_LAB_RF_H
#define SIM_LAB_RF_H
#include <stdint.h>

/* One offline stream. Bandwidth 10 or 20 MHz. PAL 640×288 or NTSC 640×240
 * packed RGBA. Each output needs RF_CAPACITY bytes. Returns phase-8 sample
 * count at 15.36 MS/s. A positive clock error shortens the camera field.
 * On restart, include an unsynchronized interval before the new field. */
#define RF_CAPACITY 320000
void rf_reset(int pal, unsigned seed, int bandwidth_mhz);
int rf_field(const uint8_t *rgba, uint8_t *impaired, uint8_t *reference, float cnr_db, float echo,
             float interference, float fade, int hits, float ppm, int restart);

#ifdef LAB_ANTENNA
/* A third, independent front end consumes the impaired IQ in parallel with A.
 * Native only. The ordinary viewer and preview keep their previous API. */
extern uint8_t rf_trial[RF_CAPACITY];
/* LAB_RF_STATE only. The pointer must be into the current B phase block. */
uint8_t rf_piece_flags(const uint8_t *phase);
void rf_array_start(float strength);
void rf_array_clear(void);
void rf_array_gap(unsigned lost);
void rf_array_replay(const uint8_t *iq, int n, unsigned lost, uint8_t *out);
int rf_array_report(void);
#endif
#endif

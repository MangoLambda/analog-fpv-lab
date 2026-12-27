// SPDX-License-Identifier: AGPL-3.0-or-later
#ifndef ANALOG_LAB_RESCUE_SYNC_H
#define ANALOG_LAB_RESCUE_SYNC_H

#include "../../../mod/view/fm_cvbs_demod.h"

/* An initial PAL field can be timed with the six broad pulses of NTSC
 * before the standard vote settles. A one-half-line error can then become
 * a persistent one-line displacement. Confirm both edges of the entire
 * broad train in the upstream flywheel's existing half-line history.
 * No pulse, output, field completion or lock flag is synthesized here.
 * Run after each input piece, while the decoder is in vertical blanking. */
static inline void rescue_sync(fm_cvbs_demod_t *d, int ends) {
    if (ends > 1 || !d->flywheel || !d->hsync_locked || !d->v_locked ||
        d->cur_line < 3 || d->cur_line > 8 || d->h_q < .35f || d->vh_n < 16 ||
        d->vh_line + 1u != d->line_ctr)
        return;
    const int pal = d->v_len >= 312 && d->v_len <= 313;
    if (!pal && !(d->v_len >= 262 && d->v_len <= 263)) return;
    if (d->detected_std != (pal ? CVBS_STD_PAL : CVBS_STD_NTSC)) return;
    const float nominal = (float)d->sample_rate_hz / (pal ? 15625.f : 15734.2657f);
    if (d->p_est < .999f * nominal || d->p_est > 1.001f * nominal) return;
    const unsigned broad = pal ? 5 : 6;
    for (unsigned back = broad + 2; back <= 14; ++back) {
        const uint32_t first = 2u * d->line_ctr - back;
        const float *h = d->vh;
        if (h[(first - 2) & 15] > .4f || h[(first - 1) & 15] > .4f ||
            h[(first + broad) & 15] > .4f || h[(first + broad + 1) & 15] > .4f)
            continue;
        unsigned i = 0;
        while (i < broad && h[(first + i) & 15] > .55f) ++i;
        if (i != broad) continue;
        const int since = (int)((back + 1) / 2);
        const int second = first & 1u;
        const int error = 2 * (d->cur_line - since) + second - (d->vs_frac >= .5f);
        if (!error || error < -3 || error > 3) return;
        /* A whole-line cadence can be legitimate on progressive cameras.
         * Restore alternating half-lines only after observing the exact
         * spacing from a preceding pulse train. */
        const uint32_t interval = first - d->vw_last;
        if (d->vw_last && interval == (pal ? 625u : 525u))
            d->v_len = .5f * (float)interval;
        d->cur_line = since;
        d->vs_frac = second ? .75f : .25f;
        d->v_dev = 0;
        d->vw_hits = 0;
        return;
    }
}

#endif

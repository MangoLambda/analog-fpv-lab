// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "filter.h"
#include "../rescue/detail.h"
#include "../rescue/sync.h"
#include "tone.h"
#include "blend.h"
#include "gate.h"
#include "ceva/lag_simd.h"

static struct {
    control gate;
    tone_table tone;
    int8_t lag[IQP_SMALL_N];
    uint8_t weight[(IQP_SMALL_N+GROUP-1)/GROUP];
    uint8_t previous, rotation, up;
} fm;

uint32_t array_metrics(void) {
    return (fm.gate.veto ? 16 : 0) | (fm.gate.mix ? 32 : 0) |
           (fm.gate.flags & TRACK ? 64 : 0) | (fm.gate.flags & RESTORE ? 128 : 0);
}
uint8_t array_flags(void) { return fm.gate.flags; }

void array_reset(int pal, int bandwidth_mhz) {
    memset(&fm, 0, sizeof fm);
    fm.gate.pal = pal;
    fm.gate.wide = bandwidth_mhz == 20;
    tone_init(&fm.tone, pal);
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    /* No access to raw antennas or edits to the coherent sum. */
    (void)iq; (void)dc; (void)mixed;
    fm.gate.flags = fm.gate.mix = fm.gate.veto = 0;
    if (!(strength > 0) || (unsigned)up > 3 || n > (int)IQP_SMALL_N || (stride != 2 && stride != 4)) return 0;
    fm.up = (uint8_t)up;
    qualify(&fm.gate, base, strength);
    /* After weak lock, the decoder can retain different line-level
     * estimates even once FM is back on the direct path. Keep only
     * spatial row cleanup while the noisy level estimates settle. */
    if (fm.gate.snr >= (fm.gate.wide ? 6000 : 10000)) fm.gate.release = 0;
    else if (fm.gate.mix) fm.gate.release = 2048;
    else if (fm.gate.release > 0) {
        --fm.gate.release;
        fm.gate.flags |= RESTORE;
    }
    if (n < 128) fm.gate.flags = fm.gate.mix = 0;
    return 0;
}

int array_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw) {
    if (!fm.gate.mix) return 0;
    iqlp_begin(lp);
    const int16_t *i = iqlp_i(lp)-3, *q = iqlp_q(lp)-3;
    tone_weights(i, q, n, &fm.tone, fm.weight);
    int c[4] = {12770, 2856, -1378, 329};
    const int weak[4] = {10600, 4440, -1320, -228};
    for (int j=0; j<4; ++j) c[j] += ((weak[j]-c[j])*fm.gate.mix+128)>>8;
    dual_filter(i,q,n,c,lut,raw);
    dual_lag_batch(i,q,n,fm.up,fm.lag);
    iqlp_kept(lp,n);
    return 1;
}

/* Operate on increments after offset measurement and correction. The
 * lab transports angles, so integrate just the repair modulo one turn.
 * The constant phase origin is harmless when returning to #49. */
int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    (void)mixed; (void)strength;
    if (!fm.gate.mix) {
        if (n > 0) fm.previous = phase[n-1];
        if (fm.rotation)
            for (int j=0; j<n; ++j) phase[j] += fm.rotation;
        return 0;
    }
    dual_blend(phase, fm.lag, fm.weight, n, fm.gate.mix, fm.gate.tip, &fm.previous, &fm.rotation);
    return 1;
}

void array_sync(fm_cvbs_demod_t *d, int ends, uint8_t flags) {
    if (flags & TRACK) rescue_sync(d, ends);
}
void array_rows_state(field_t *f, const uint8_t lines[][FIELD_W],
                      int first, int end, uint8_t flags, float strength) {
    if (flags & WEAK) rescue_weak(f, lines, first, end, strength, flags & DEEP);
    else if (flags & RESTORE) rescue_detail(f, lines, first, end, strength);
}

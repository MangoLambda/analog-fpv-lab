// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "../covmrc/stability.h"

/* The control side sees just the eight #49 weight bytes and its SNR.
 * Keep the weak-recovery motion test on the same two time scales.
 * The sample loops below this gate are integer only. */
enum { TRACK = 1, RESTORE = 2, WEAK = 4, DEEP = 8 };
typedef struct {
    stability fast, slow;
    unsigned age;
    float snr, mean, concentration;
    int pal, wide, moving, aligned, mix, tip, veto, release;
    uint8_t flags;
} control;

static float alignment(const stability *track, const cp_mrc4_t *m) {
    cf d[4];
    for (int a = 0; a < 4; ++a) d[a] = m->W[2*a] - I*m->W[2*a+1];
    float power = crealf(dot(d,d)), score = 0;
    for (int j = 0; j < 4; ++j)
        for (int k = 0; k <= j; ++k)
            score += (j == k ? 1 : 2) * crealf(conjf(d[j]) * track->history.a[j][k] * d[k]);
    return power > 0 ? score/power : 0;
}

static void qualify(control *g, const cp_mrc4_t *base, float strength) {
    g->mix = g->flags = 0;
    if (!g->age) g->mean = g->snr = base->snr;
    g->snr += (base->snr-g->snr)/32;
    g->mean += (g->snr-g->mean)/256;
    if (!(g->age++ & 7)) {
        stable(&g->slow, base);
        float p = 0;
        for (int a = 0; a < 4; ++a)
            for (int b = 0; b <= a; ++b)
                p += (a == b ? 1 : 2)*norm2(g->slow.history.a[a][b]);
        g->concentration = p;
    }
    int stable_now = stable(&g->fast, base);
    g->veto = 1;
    if (g->slow.blocks < 40 || g->snr >= 48000) return;
    /* A reflected carrier often snaps straight back after a short
     * burst. Requalify only on repeated agreement with its old bearing.
     * A diffuse channel must still wait for a stable spatial history. */
    float align = alignment(&g->slow, base);
    if (align < .41f || base->snr > 3.f*g->mean) {
        g->moving = 32;
        g->aligned = 0;
    }
    if (g->moving) {
        int same = g->concentration > .60f && g->concentration < .85f && align > .56f &&
                   g->snr < (g->wide ? 900 : 1500) &&
                   base->snr > .4f*g->mean && base->snr < 2.f*g->mean;
        g->aligned = same ? g->aligned+1 : 0;
        if (g->aligned < 3) {
            --g->moving;
            return;
        }
        g->moving = 0;
    }
    int steady = stable_now && g->concentration > .65f &&
                 g->snr > .72f*g->mean && g->snr < 1.4f*g->mean;
    int reflected = g->concentration > .52f && g->snr > .50f*g->mean &&
                    g->snr < 1.8f*g->mean && g->snr < (g->wide ? 900 : 1500);
    if (!steady && !reflected) return;
    g->veto = 0;
    g->flags = TRACK;
    if (g->snr < (g->wide ? 1700 : 3000)) g->flags |= RESTORE;
    float level = g->snr * (g->wide ? .020f : .012f);
    g->mix = (int)(256 * strength * fminf(1, fmaxf(0, (16-level)/5)) + .5f);
    if (!g->mix) return;
    if (level < 12) g->flags |= WEAK;
    if (level < 5) g->flags |= DEEP;
    float knee = !g->wide ? 8 : g->concentration < .79f ? 7 : 5.5f;
    g->tip = (g->pal ? 40 : 38) + (int)fminf(11,level)
             - (int)fminf(g->wide ? 3 : 5, fmaxf(0, knee-level));
}

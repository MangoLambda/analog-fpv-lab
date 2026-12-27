// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdlib.h>
#include <string.h>
#include "../../../mod/view/picture.h"

/* FM clicks can also be narrow white strokes. Require two flat shoulders
 * outside the impulse and agreement from the preceding line. Keep very
 * high contrast marks intact to protect text, and retain at least 1/4
 * of the original sample even for accepted repairs. */
static inline void rescue_impulses(const uint8_t *src, uint8_t *dst,
                                   const uint8_t *above, const uint8_t *mask, int span, int mix) {
    for (int b = 1; b < FIELD_W / 8 - 1; ++b) {
        unsigned flags = mask[b];
        while (flags) {
            int x = 8 * b + __builtin_ctz(flags);
            flags &= flags - 1;
            int l = src[x-4] + src[x-5] + src[x-6];
            int r = src[x+4] + src[x+5] + src[x+6];
            if (abs(l-r) > 2 * span) continue;
            int center = (l+r+3) / 6;
            int delta = center - src[x];
            if (abs(delta) > span && abs(delta) < 144 && abs(center-above[x]) < span &&
                abs(src[x-4]-src[x-6]) < span && abs(src[x+4]-src[x+6]) < span)
                dst[x] = (uint8_t)((32 * src[x] + delta * mix + 16) >> 5);
        }
    }
}

/* The RF gate admits only qualified packets. The decoder's sync-tip
 * noise (four units per luma code) controls the local acceptance range.
 * Read the decoder output directly, so an upstream temporal hold on a
 * previous line cannot propagate here. No later line is needed. */
static inline void rescue_detail(field_t *f, const uint8_t lines[][FIELD_W],
                      int first, int end, float strength) {
    if (!(strength > 0)) return;
    const int blend = strength >= 1 ? 32 : (int)(strength * 32 + .5f);
    for (int y = first; y < end; ++y) {
        const int tip = f->tip[y];
        if (tip < 16 || f->noise[y] >= LOST_NOISE) continue;
        const int reach = tip > 68 ? 46 : 12 + tip / 2;
        const uint8_t *raw = lines[y];
        uint8_t *dst = f->y[y];
        const uint8_t *above = y ? lines[y-1] : raw;
        /* Blend towards [1 2 2 2 1]/8 on flat patches. Reject either
         * slope or curvature on this line and on the preceding line. */
        for (int x = 2; x < FIELD_W - 2; ++x) {
            int p = raw[x];
            int a = raw[x-2] - p, b = raw[x-1] - p;
            int c = raw[x+1] - p, d = raw[x+2] - p;
            int flat = (abs(a+b-c-d) < 38) & (abs(b-c) < reach) & (abs(a+d) < 2 * reach) &
                       (abs(above[x-2]-above[x+2]) < 24) &
                       (abs(2*above[x]-above[x-2]-above[x+2]) < 38);
            int sum = (a+d + 2*(b+c)) & -flat;
            dst[x] = (uint8_t)((256 * p + sum * blend + 128) >> 8);
        }
        if (y && tip >= 28 && f->noise[y-1] < LOST_NOISE)
            rescue_impulses(raw, dst, lines[y-1], f->click[y], reach, (3*blend+2)/4);
    }
}

/* A centred spatial estimate on the current row only. An independent
 * check on the preceding row helps retain thin vertical structures. */
static inline void rescue_weak(field_t *f, const uint8_t lines[][FIELD_W],
                      int first, int end, float strength, int deep) {
    int amount = (int)(strength*32 + .5f);
    for (int row = first; row < end; ++row) {
        if (f->noise[row] >= LOST_NOISE) continue;
        const uint8_t *src = lines[row];
        uint8_t *dst = f->y[row];
        const uint8_t *up = row && f->noise[row-1] < LOST_NOISE ? lines[row-1] : src;
        for (int j=3;j<FIELD_W-3;++j) {
            int center = src[j];
            int l = src[j-3]+2*src[j-2]+3*src[j-1];
            int r = src[j+3]+2*src[j+2]+3*src[j+1];
            int avg = (l+r+4*center+8)>>4;
            int edge = (abs(l-r)>430) | ((abs(center-avg)>42) & (abs(center-up[j])<24));
            int prior = (up[j-2] + up[j+2] + 2*(up[j-1] + up[j] + up[j+1]) + 4) >> 3;
            int diff = prior - avg;
            int vertical = deep ? (diff+1)>>1 : (diff*3+4)>>3;
            int estimate = avg + (vertical & -(abs(diff)<(deep ? 84 : 56)));
            int mix = edge ? amount/4 : amount;
            dst[j] = (uint8_t)(center + (((estimate-center)*mix+16)>>5));
        }
    }
}

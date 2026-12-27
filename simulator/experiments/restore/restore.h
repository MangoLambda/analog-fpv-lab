// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* The packet is available before this callback. Estimate RF roughness on
 * adjacent FM increments sampled across it. A packet can release parts of
 * several lines, so use the decoder's local evidence to locate bad pixels. */
static int restore_roughness(const uint8_t *phase, int n) {
    int rough = 0;
    for (int k = 2; k < n; k += 4) {
        int d = (int8_t)(phase[k] - phase[k-1]);
        int prev = (int8_t)(phase[k-1] - phase[k-2]);
        rough += abs(d-prev) > 24;
    }
    return 1024 * rough / n;
}

/* Use only pixels of the released line. Source values stay immutable
 * within the pass, so the result has no scan-direction bias. */
static inline void restore_plane(uint8_t *p, int width, int radius, int threshold, int mix) {
    uint8_t raw[FIELD_W];
    memcpy(raw, p, width);
    for (int x = 2; x < width-2; ++x) {
        int a = raw[x-radius], b = raw[x+radius], mid = raw[x];
        int d = a+b-2*mid;
        int flat = (abs(a-b) < threshold) & (abs(d) < 2*threshold)
                 & (abs(raw[x-2] - raw[x+2]) < threshold);
        /* Mask before multiplication so every product fits a signed
         * 16-bit lane, even for a full-range impulse. */
        int16_t delta = (int16_t)(d & -flat);
        int16_t step = (int16_t)(delta*mix + 128);
        p[x] = (uint8_t)(mid + (step >> 8));
    }
}

/* A large phase step alone can be real white text. A local spike also
 * needs agreeing shoulders, a short isolated excursion and support from
 * the preceding line. Read that line only as a veto, never copy it. */
static void restore_clicks(field_t *field, int y, int mix) {
    if (!y) return;
    uint8_t *p = field->y[y];
    const uint8_t *above = field->y[y-1];
    uint8_t raw[FIELD_W];
    memcpy(raw, p, FIELD_W);
    for (int b = 1; b < FIELD_W/8-1; ++b) {
        unsigned flags = field->click[y][b];
        while (flags) {
            int x = b*8 + __builtin_ctz(flags);
            flags &= flags-1;
            int a = raw[x-4], z = raw[x+4], mid = (a+z+1)/2;
            int delta = mid-raw[x];
            if (abs(a-z) <= 20 && abs(mid-above[x]) < 20 && abs(delta) > 32 &&
                abs(mid-raw[x-5]) < 20 && abs(mid-raw[x+5]) < 20)
                p[x] = (uint8_t)(raw[x] + ((delta*mix + 64) >> 7));
        }
    }
}

static void restore_rows(field_t *field, int first, int end, const uint8_t *phase,
                         int n, float strength) {
    if (n < 128 || !phase || !(strength > 0)) return;
    int rough = restore_roughness(phase, n);
    if (rough < 6) return;
    int mix = (int)(strength * 64 + .5f);
    for (int y = first; y < end; ++y) {
        int tip = field->tip[y];
        if (tip < 12 || field->noise[y] >= LOST_NOISE) continue;
        int threshold = tip > 48 ? 24 : 12 + tip/4;
        restore_clicks(field, y, mix);
        restore_plane(field->y[y], FIELD_W, 1, threshold, mix);
        /* The receiver already removes faint colour in heavy snow. */
        if (rough < 60 && tip < 48)
            for (int c = 0; c < 2; ++c)
                restore_plane(field->c[c][y], FIELD_W/2, 2, 20, mix);
    }
}

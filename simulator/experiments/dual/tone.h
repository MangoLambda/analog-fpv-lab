// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <math.h>
#include <stdint.h>

/* Demodulate at a fixed negative sync frequency. Six groups that share
 * a common oscillator form one window. The magnitude cancels the window's
 * initial phase. Periods are multiples of 64 for the vector kernel. */
enum { GROUP = 4, SPAN = 6, WINDOW = GROUP*SPAN, PRE = (WINDOW-GROUP)/2 };
typedef struct {
    int16_t c[320], s[320];
    int period;
} tone_table;

static void tone_init(tone_table *t, int pal) {
    t->period = pal ? 320 : 256;
    double omega = 6.2831853071795864769 * (pal ? 63 : 49) / t->period;
    for (int j = 0; j < t->period; ++j) {
        t->c[j] = (int16_t)lrint(8192*cos(j*omega));
        t->s[j] = (int16_t)lrint(8192*sin(j*omega));
    }
}

typedef struct { int32_t r, s, power; } tone_sum;

/* Loaded #49 I/Q is a multiple of 16 and at most 16384 in magnitude.
 * The two components are Q2 after rotation by a Q13 unit phasor.
 * A one-step complex multiply mirrors the DSP's combined rounding. */
static inline tone_sum tone_four(const int16_t *i, const int16_t *q,
                                 const tone_table *t, int at) {
    int r = 0, s = 0, p = 0;
    for (int j = 0; j < GROUP; ++j) {
        int x = i[j] >> 4, y = q[j] >> 4;
        int c = t->c[at+j], v = t->s[at+j];
        r += (x*c - y*v) >> 11;
        s += (x*v + y*c) >> 11;
        p += x*x + y*y;
    }
    return (tone_sum){r,s,p};
}

/* Map coherent energy / (24 * total energy) from 0.145..0.225 to
 * 0..128. Four-bit steps avoid reciprocal tables and lane divisions.
 * After rounding Q2 down to half units, a full IQ16 rail input has
 * magnitude <=34766. Squared magnitude and 6*power fit signed 32 bits.
 * Shift both down together before the compare ladder. */
static inline int confidence(tone_sum sum) {
    int r = (sum.r+4) >> 3, s = (sum.s+4) >> 3;
    int mag = (r*r+s*s+128) >> 8;
    int p = (6*sum.power+128) >> 8;
    if (!p) return 0;
    int v = 400*mag - 57*p;
    if (v <= 0) return 0;
    if (v >= 32*p) return 128;
    int bits = 0;
    for (int step = 16; step >= 2; step >>= 1) {
        int take = -(v >= step*p);
        v -= take & (step*p);
        bits |= take & step;
    }
    return bits*4;
}

static inline tone_sum tone_update(tone_sum total, tone_sum prev, tone_sum next) {
    return (tone_sum){total.r + next.r - prev.r, total.s + next.s - prev.s,
                      total.power + next.power - prev.power};
}

/* The first 10 samples come from the existing FIR history. Finish at
 * n-1 even when the final group is short. That clamped window can start
 * between groups and is calculated once. Never inspect a later piece. */
static void tone_weights(const int16_t *i, const int16_t *q, int n,
                         const tone_table *t, uint8_t *weights) {
    tone_sum history[SPAN] = {0}, sum = {0};
    int at = 0, count = 0, slot = 0;
    for (int j = -PRE; j+GROUP <= n; j += GROUP) {
        tone_sum g = tone_four(i+j, q+j, t, at);
        sum = tone_update(sum, history[slot], g);
        history[slot] = g;
        if (++slot == SPAN) slot = 0;
        at += GROUP;
        if (at == t->period) at = 0;
        if (j+GROUP >= WINDOW-PRE) weights[count++] = (uint8_t)confidence(sum);
    }
    if ((n+PRE) % GROUP) {
        sum = (tone_sum){0};
        for (int j = 0; j < WINDOW; j += GROUP)
            sum = tone_update(sum, (tone_sum){0}, tone_four(i+n-WINDOW+j, q+n-WINDOW+j, t, j));
    }
    uint8_t last = (uint8_t)confidence(sum);
    for (; count*GROUP < n; ++count) weights[count] = last;
}

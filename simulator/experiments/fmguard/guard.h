// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    int power, dev, freq, age, tail, held;
    int window, hits, quiet;
    unsigned high;
    uint8_t last, rotation;
} fm_guard_state;

static fm_guard_state fm_guard;

static void fm_guard_reset(void) {
    fm_guard = (fm_guard_state){0};
}

static inline int fm_power(const uint8_t *mixed, int k) {
    int i = (int8_t)mixed[2*k], q = (int8_t)mixed[2*k+1];
    return i*i + q*q;
}

/* With no recent evidence of an interferer, sample the envelope sparsely.
 * A candidate surge admits full-rate observation on subsequent pieces.
 * Rotate uniformly if a previous repair left a phase offset. */
static void fm_probe(fm_guard_state *s, const uint8_t *mixed, uint8_t *phase, int n) {
    s->high = 0;
    s->tail = s->held = 0;
    for (int k = 3; k < n; k += 4) {
        int power = fm_power(mixed, k);
        if (!s->age) s->power = power << 7;
        int level = s->power >> 7;
        int threshold = 2*level + (s->dev >> 6) + 64;
        s->power += 4 * (power - level);
        s->dev += 4 * (abs(power - level) - (s->dev >> 7));
        if (s->age < 384) s->age += 4;
        else if (power > threshold && fm_power(mixed,k-1) > threshold &&
                 fm_power(mixed,k-2) > threshold && fm_power(mixed,k-3) > threshold)
            s->window = 8192;
    }
    s->last = phase[n-1];
    if (s->rotation)
        for (int k = 0; k < n; ++k) phase[k] += s->rotation;
}

/* A saturated impulse can swamp several consecutive discriminator samples.
 * Use the existing IQ filter's three-sample group delay to flag the surge
 * as it reaches the phase output. Never read beyond the current IQ pair. */
static int fm_guard_process(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    if (!(strength > 0) || n <= 0) return 0;
    if (!fm_guard.window && n >= 128) {
        fm_probe(&fm_guard, mixed, phase, n);
        return 0;
    }
    const int blend = (int)(256 * strength + .5f);
    fm_guard_state s = fm_guard;
    int changed = 0;
    for (int k = 0; k < n; ++k) {
        int power = fm_power(mixed, k);
        int step = (int8_t)(phase[k] - s.last);
        s.last = phase[k];
        if (!s.age) s.power = power << 7;
        int level = s.power >> 7;
        int high = power > 2*level + (s.dev >> 6) + 64;
        s.high = (s.high << 1) | high;
        if (s.age < 384) ++s.age;
        if (s.window && !--s.window) s.hits = 0;
        if (s.quiet) --s.quiet;
        /* Require three distinct surges with erratic FM before acting.
         * Gain steps, deep fades and ordinary colour edges can each
         * satisfy one of these conditions in isolation. */
        if ((s.high & 15) == 15 && !s.quiet && s.age >= 384 &&
            abs(step - (s.freq >> 2)) > 48) {
            if (s.hits < 3) ++s.hits;
            s.window = 8192;
            s.quiet = 40;
        }
        /* Once qualified, start sooner on a pair of high powers and
         * cover the trailing IQ filter response. A prolonged change of
         * level has to train the estimator again after 24 samples. */
        if ((s.high & 3) == 3 && s.hits >= 3) s.tail = 6;
        if (s.tail && s.held < 24) {
            int predicted = (s.freq + 2) >> 2;
            int adjust = ((predicted - step)*blend + 128) >> 8;
            /* Keep the correction modulo one turn. Ending a repair by
             * reverting to the raw absolute phase would make a new click. */
            s.rotation += adjust;
            changed |= adjust != 0;
            ++s.held;
        } else {
            s.power += power - level;
            s.dev += abs(power - level) - (s.dev >> 7);
            if (abs(step) < 72) s.freq += step - ((s.freq + 2) >> 2);
        }
        if (s.tail) --s.tail;
        else s.held = 0;
        phase[k] += s.rotation;
    }
    fm_guard = s;
    return changed;
}

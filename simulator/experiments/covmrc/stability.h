// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <complex.h>

typedef float complex cf;
typedef struct { cf a[4][4]; } covariance;

static inline float norm2(cf x) { return crealf(x)*crealf(x) + cimagf(x)*cimagf(x); }

static inline cf dot(const cf a[4], const cf b[4]) {
    cf v = 0;
    for (int j = 0; j < 4; ++j) v += conjf(a[j]) * b[j];
    return v;
}

/* Compare rank-one spatial projectors, invariant to a common FM phase
 * rotation. A fading or switched array rapidly loses concentration. The
 * history qualifies interventions, never delays a packet. */
typedef struct {
    covariance history;
    int blocks;
} stability;

static int stable(stability *s, const cp_mrc4_t *base) {
    cf v[4];
    for (int i = 0; i < 4; i++) v[i] = base->W[2*i] - I * base->W[2*i+1];
    float norm = crealf(dot(v, v));
    if (!(norm > 0)) {
        *s = (stability){0};
        return 0;
    }
    if (s->blocks < 48) ++s->blocks;
    float alpha = 1.f/s->blocks;
    float energy = 0;
    for (int i = 0; i < 4; ++i) {
        for (int k = 0; k <= i; ++k) {
            cf *p = &s->history.a[i][k];
            *p += alpha * (v[i]*conjf(v[k])/norm - *p);
            energy += (i == k ? 1 : 2)*norm2(*p);
        }
    }
    return s->blocks >= 40 && energy > .80f;
}

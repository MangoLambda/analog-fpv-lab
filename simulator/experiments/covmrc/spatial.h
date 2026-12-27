// SPDX-License-Identifier: AGPL-3.0-or-later
/* Estimate the desired direction from the centre of the channel and the
 * interfering direction from its edges. These filters are estimators only.
 * Every output is still a weighted sum of the four *current* IQ samples. */
#pragma once
#include <complex.h>
#include <math.h>
#include <stdlib.h>

#include "stability.h"

static inline void read_arms(const uint32_t *p, int stride, int dc, cf x[4]) {
    for (int k = 0; k < 2; ++k) {
        uint32_t v = stride == 4 ? cp_shadd8(p[k], p[k+2]) : p[k];
        for (int j = 0; j < 2; ++j) {
            x[2*k+j] = ((int8_t)v + .25f * dc) + I * ((int8_t)(v >> 8) + .25f * dc);
            v >>= 16;
        }
    }
}

static inline void accumulate(covariance *m, const cf x[4]) {
    for (int j = 0; j < 4; ++j)
        for (int k = 0; k <= j; ++k) m->a[j][k] += x[j] * conjf(x[k]);
}

static float dominant(covariance *m, cf u[4], float *trace) {
    *trace = 0;
    int a = 0;
    for (int j = 0; j < 4; ++j) {
        *trace += crealf(m->a[j][j]);
        if (crealf(m->a[j][j]) > crealf(m->a[a][a])) a = j;
        for (int k = 0; k < j; ++k) m->a[k][j] = conjf(m->a[j][k]);
    }
    if (*trace < 1) return 0;
    cf v[4] = {0};
    v[a] = 1;
    float eigen = 0;
    for (int it = 0; it < 4; ++it) {
        for (int j = 0; j < 4; ++j) {
            u[j] = 0;
            for (int k = 0; k < 4; ++k) u[j] += m->a[j][k] * v[k];
        }
        eigen = crealf(dot(v, u));
        float energy = crealf(dot(u, u));
        if (!(energy > 0)) return 0;
        float inv = 1 / sqrtf(energy);
        for (int j = 0; j < 4; ++j) v[j] = u[j] *= inv;
    }
    return eigen / *trace;
}

/* Positive diagonal loading bounds sensitivity to a noisy steering vector.
 * Solve L L^H w = d. A positive scalar normalization is immaterial to FM. */
static int loaded(const covariance *r, float load, const cf d[4], cf w[4]) {
    cf l[4][4] = {{0}};
    for (int i = 0; i < 4; ++i) {
        for (int j = 0; j <= i; ++j) {
            cf v = r->a[i][j];
            for (int k = 0; k < j; ++k) v -= l[i][k] * conjf(l[j][k]);
            if (i == j) {
                float pivot = crealf(v) + load;
                if (!(pivot > 0)) return 0;
                l[i][j] = sqrtf(pivot);
            } else l[i][j] = v / crealf(l[j][j]);
        }
        cf v = d[i];
        for (int j = 0; j < i; ++j) v -= l[i][j] * w[j];
        w[i] = v / crealf(l[i][i]);
    }
    for (int i = 3; i >= 0; --i) {
        cf v = w[i];
        for (int j = i+1; j < 4; ++j) v -= conjf(l[j][i]) * w[j];
        w[i] = v / crealf(l[i][i]);
    }
    return 1;
}

/* Set the phase in #49's frame, crossfade and round within its byte budget. */
static int apply_weights(const cp_mrc4_t *base, const cf w[4], float mix,
                         const uint32_t *p, int n, int stride, int dc, int up, uint8_t *dst) {
    cf original[4], q[4];
    for (int j = 0; j < 4; ++j) original[j] = base->W[2*j] - I*base->W[2*j+1];
    cf phase = dot(w, original);
    float e = norm2(phase), len = crealf(dot(w,w)), ref = crealf(dot(original,original));
    if (!(e > 1e-5f * ref * len)) return 0;
    phase *= sqrtf(ref/(e*len));
    float total = 0, peak = 0;
    for (int j = 0; j < 4; ++j) {
        q[j] = conjf((1-mix)*original[j] + mix*phase*w[j]);
        float a = fabsf(crealf(q[j])), b = fabsf(cimagf(q[j]));
        total += a+b;
        peak = fmaxf(peak, fmaxf(a,b));
    }
    if (!(total > 0)) return 0;
    float scale = fminf((CP_W_SUM-4) / total, 126.f / peak);
    cp_mrc4_t c = {0};
    int br = 0, bi = 0;
    for (int j = 0; j < 4; ++j) {
        int r = c.W[2*j] = (int8_t)roundf(crealf(q[j])*scale);
        int i = c.W[2*j+1] = (int8_t)roundf(cimagf(q[j])*scale);
        br += r-i;
        bi += r+i;
    }
    c.b[0] = (br*dc) >> 2;
    c.b[1] = (bi*dc) >> 2;
    cp_mrc4_block(&c, p, n, stride, up, dst);
    return 1;
}

/* A cheap test of the upstream sum. Baseband video tends to advance
 * smoothly. Gate the matrix work on excess energy at the channel edges.
 * Thin the stream, not the spacing of the three samples being compared. */
static int suspect_edge(const uint8_t *mixed, int n) {
    const int8_t *s = (const int8_t *)mixed;
    int lo = 0, hi = 0, rot = 0;
    for (int i = 4; i < n*2; i += 32) {
        int xr = s[i-2]-s[i-4], xi = s[i-1]-s[i-3];
        rot += xr*(s[i+1]-s[i-1]) - xi*(s[i]-s[i-2]);
        for (int k = i; k <= i+1; k++) {
            int left = s[k-4] + s[k], mid = 2 * s[k-2];
            lo += (left + mid) * (left + mid);
            hi += (left - mid) * (left - mid);
        }
    }
    return hi > lo / 14 && abs(rot) * 9 > hi;
}

/* A single noisy arm also gives a large leading eigenvalue. Require
 * mutual coherence away from the diagonal before suppressing a source. */
static int correlated(const covariance *m) {
    float cross = 0, power = 0;
    for (int j = 0; j < 4; ++j)
        for (int k = 0; k < j; ++k) {
            cross += norm2(m->a[j][k]);
            power += crealf(m->a[j][j]) * crealf(m->a[k][k]);
        }
    return cross > .20f * power;
}

/* A stable history can outlast a sudden change of direction. Check the
 * instantaneous centre eigenvector against that history before nulling. */
static float agreement(const stability *track, const cf d[4]) {
    float score = 0;
    for (int j = 0; j < 4; ++j)
        for (int k = 0; k <= j; ++k)
            score += (j == k ? 1 : 2) * crealf(conjf(d[j]) * track->history.a[j][k] * d[k]);
    return score;
}

static int spatial_combine(const stability *track, const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                           int up, uint8_t *mixed, float strength, int mvdr) {
    if (!(strength > 0) || n < 512 || !suspect_edge(mixed, n)) return 0;
    covariance centre = {0}, edge = {0};
    for (int k = 2; k < n; k += 32) {
        cf a[4], b[4], c[4];
        read_arms(iq + (k-2)*stride, stride, dc, a);
        read_arms(iq + (k-1)*stride, stride, dc, b);
        read_arms(iq + k*stride, stride, dc, c);
        for (int j = 0; j < 4; j++) {
            a[j] += c[j];
            c[j] = a[j] - 2*b[j];
            a[j] += 2*b[j];
        }
        accumulate(&centre, a);
        accumulate(&edge, c);
    }
    if (!correlated(&edge)) return 0;
    cf d[4], u[4], w[4];
    float high, low;
    float fraction = dominant(&edge, u, &high);
    if (fraction < .57f || dominant(&centre, d, &low) < .48f || high < .15f * low) return 0;
    if (track && agreement(track, d) < .80f) return 0;
    cf projection = dot(u, d);
    float overlap = norm2(projection);
    if (overlap > .68f || overlap < .01f) return 0;
    if (mvdr) {
        if (!loaded(&edge, .035f * high, d, w)) return 0;
    } else {
        /* Spatial whitening under a single interferer plus white noise.
         * Shrink the principal component and keep the orthogonal projection. */
        float residual = (1 - fraction) / 3;
        float shrink = (fraction - residual) / (fraction + .035f);
        for (int j = 0; j < 4; ++j) w[j] = d[j] - shrink * u[j] * projection;
    }
    return apply_weights(base, w, strength, iq, n, stride, dc, up, mixed);
}

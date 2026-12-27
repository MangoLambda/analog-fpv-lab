// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "../covmrc/spatial.h"

/* Block the direction d, estimate one interference reference in the
 * orthogonal subspace and solve its scalar regularized least squares gain.
 * The resulting correction is orthogonal to d before byte quantization. */
static int cancel(const stability *s, const cp_mrc4_t *base, const uint32_t *iq, int n, int stride,
                  int dc, int up, uint8_t *mixed, float strength) {
    if (n < 512 || !suspect_edge(mixed, n)) return 0;
    covariance low = {0}, high = {0};
    float scale = 0;
    for (int k = 2; k < n; k += 24) {
        cf a[4], b[4], c[4];
        read_arms(iq+(k-2)*stride, stride, dc, a);
        read_arms(iq+(k-1)*stride, stride, dc, b);
        read_arms(iq+k*stride, stride, dc, c);
        float p = 0;
        for (int j = 0; j < 4; ++j) {
            a[j] += c[j];
            c[j] = a[j] - 2*b[j];
            a[j] += 2*b[j];
            p += norm2(a[j])+norm2(c[j]);
        }
        /* Winsorize high-energy vectors without rotating them. */
        float clip = scale > 0 && p > 3*scale ? sqrtf(3*scale/p) : 1.f;
        scale += (clip*clip*p-scale) * (k == 2 ? 1 : .125f);
        for (int j = 0; j < 4; ++j) {
            a[j] *= clip;
            c[j] *= clip;
        }
        accumulate(&low, a);
        accumulate(&high, c);
    }
    cf d[4], v[4], u[4], w[4];
    float lo, hi;
    if (!correlated(&high) || dominant(&low, d, &lo) < .5f ||
        dominant(&high, u, &hi) < .55f || hi < .13f*lo || agreement(s,d) < .80f ||
        norm2(dot(d,u)) > .65f) return 0;
    for (int i = 0; i < 4; ++i) {
        v[i] = 0;
        for (int j = 0; j < 4; ++j) v[i] += high.a[i][j]*d[j] / hi;
    }
    cf along = dot(d,v);
    for (int i = 0; i < 4; ++i) v[i] -= d[i]*along;
    float energy = crealf(dot(v,v));
    if (energy < .005f) return 0;
    float power = 0;
    for (int i = 0; i < 4; ++i)
        for (int j = 0; j < 4; ++j)
            power += crealf(conjf(v[i])*high.a[i][j]*v[j]);
    float gain = fminf(.9f / sqrtf(energy), energy / (.04f*energy + power/hi));
    for (int i = 0; i < 4; ++i) w[i] = d[i] - gain*v[i];
    return apply_weights(base,w,strength,iq,n,stride,dc,up,mixed);
}

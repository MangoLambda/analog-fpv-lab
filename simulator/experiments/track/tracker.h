// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <math.h>
#include "../covmrc/stability.h"

typedef struct {
    stability guard;
    covariance slow, fast;
    cf axis[4], direction[4];
    float uncertainty;
    unsigned age;
} tr_state;

/* Independent of the samples used for the CP's sparse noise estimate.
 * Normalize by trace before smoothing so a gain change cannot dominate. */
static int tr_observe(covariance *r, const uint32_t *iq, int n, int stride, int dc) {
    int count = 0;
    for (int k = 7; k < n; k += 16) {
        const uint32_t *p = iq + k*stride;
        uint32_t pair[2] = {p[0], p[1]};
        if (stride == 4) {
            pair[0] = cp_shadd8(pair[0], p[2]);
            pair[1] = cp_shadd8(pair[1], p[3]);
        }
        const int8_t *v = (const int8_t *)pair;
        float x[4], y[4];
        for (int a = 0; a < 4; ++a) {
            float i = v[2*a] + .25f * dc, q = v[2*a+1] + .25f * dc;
            x[a] = i;
            y[a] = q;
            r->a[a][a] += i*i + q*q;
            for (int b = 0; b < a; ++b)
                r->a[a][b] += (i*x[b] + q*y[b]) + I*(q*x[b] - i*y[b]);
        }
        ++count;
    }
    float trace = 0;
    for (int a = 0; a < 4; ++a) trace += crealf(r->a[a][a]);
    if (!(trace > 32*count)) return 0;
    float scale = 1 / trace;
    for (int i = 0; i < 4; ++i) {
        r->a[i][i] *= scale;
        for (int j = 0; j < i; ++j) {
            r->a[i][j] *= scale;
            r->a[j][i] = conjf(r->a[i][j]);
        }
    }
    return count;
}

static float tr_unit(cf v[4]) {
    float p = crealf(dot(v, v));
    if (!(p > 1e-9f)) return 0;
    float inv = 1 / sqrtf(p);
    for (int i = 0; i < 4; ++i) v[i] *= inv;
    return sqrtf(p);
}

/* For R = hh^H + diag(noise), R_ij with i != j contains no receiver
 * noise in expectation. Alternating least squares fits the direction
 * without letting the noisiest diagonal select a reference antenna. */
static float tr_fit(const covariance *r, cf u[4], float noise[4]) {
    cf v[4];
    for (int i = 0; i < 4; ++i) {
        cf z = 0;
        for (int j = 0; j < 4; ++j) if (j != i) z += r->a[i][j] * u[j];
        v[i] = z / fmaxf(.12f, 1 - norm2(u[i]));
    }
    if (!tr_unit(v)) return 0;
    float cross = 0, support = 0;
    for (int i = 0; i < 4; ++i) {
        u[i] += v[i];
        for (int j = 0; j < i; ++j) {
            cf model = v[i] * conjf(v[j]);
            cross += crealf(conjf(model) * r->a[i][j]);
            support += norm2(model);
        }
    }
    if (!tr_unit(u) || support < .10f) return 0;
    float signal = cross / support;
    for (int i = 0; i < 4; ++i) {
        float n = crealf(r->a[i][i]) - signal * norm2(u[i]);
        noise[i] = fmaxf(.005f, n);
    }
    return signal;
}

/* Subtract the independent noise diagonal and project onto the fitted
 * axis. The projection sets a common phase even when one arm vanishes. */
static float tr_measure(const covariance *r, const cf u[4], const float noise[4], cf v[4]) {
    for (int i = 0; i < 4; ++i) {
        v[i] = -noise[i]*u[i];
        for (int j = 0; j < 4; ++j) v[i] += r->a[i][j]*u[j];
    }
    if (!tr_unit(v)) return 0;
    return norm2(dot(u, v));
}

#if defined(__SSE2__)
#include <emmintrin.h>
static inline __m128i tr_expand(const uint32_t *p) {
    __m128i x = _mm_loadl_epi64((const __m128i_u *)p);
    return _mm_unpacklo_epi8(x, _mm_cmpgt_epi8(_mm_setzero_si128(), x));
}

static inline __m128i tr_mix(const uint32_t *p, int stride, __m128i wr, __m128i wi) {
    __m128i x = tr_expand(p);
    if (stride == 4) x = _mm_srai_epi16(_mm_add_epi16(x, tr_expand(p+2)), 1);
    __m128i i = _mm_madd_epi16(x, wr), q = _mm_madd_epi16(x, wi);
    __m128i pair = _mm_add_epi32(_mm_unpacklo_epi32(i,q), _mm_unpackhi_epi32(i,q));
    return _mm_add_epi32(pair, _mm_srli_si128(pair, 8));
}
#endif

/* Second pass over a block already combined by the baseline. Use packed
 * signed dot products on x86, preserving the CP's rounding and DC bias. */
static void tr_combine(const cp_mrc4_t *c, const uint32_t *p, int n, int stride, int up, uint8_t *out) {
#if defined(__SSE2__)
    const int8_t *w = c->W;
    __m128i wr = _mm_setr_epi16(w[0],-w[1],w[2],-w[3],w[4],-w[5],w[6],-w[7]);
    __m128i wi = _mm_setr_epi16(w[1],w[0],w[3],w[2],w[5],w[4],w[7],w[6]);
    int i = c->b[0] + (128 >> up), q = c->b[1] + (128 >> up);
    __m128i bias = _mm_setr_epi32(i,q,i,q), shift = _mm_cvtsi32_si128(8-up);
    for (; n >= 2; n -= 2, p += stride*2, out += 4) {
        __m128i a = tr_mix(p, stride, wr, wi), b = tr_mix(p+stride, stride, wr, wi);
        __m128i z = _mm_sra_epi32(_mm_add_epi32(_mm_unpacklo_epi64(a,b), bias), shift);
        z = _mm_packs_epi32(z, z);
        uint32_t bytes = (uint32_t)_mm_cvtsi128_si32(_mm_packs_epi16(z, z));
        __builtin_memcpy(out, &bytes, sizeof bytes);
    }
#endif
    if (n) cp_mrc4_block(c, p, n, stride, up, out);
}

/* Stay in the current CP phase frame and preserve its byte budget. */
static int tr_apply(const cp_mrc4_t *base, const cf w[4], float strength, const uint32_t *iq,
                    int n, int stride, int dc, int up, uint8_t *mixed) {
    cf orig[4], blend[4];
    for (int i = 0; i < 4; ++i) orig[i] = base->W[2*i] - I * base->W[2*i+1];
    cf phase = dot(w, orig);
    float p = norm2(phase), ref = crealf(dot(orig, orig));
    if (!(p > .65f * ref)) return 0;
    phase *= sqrtf(ref / p);
    float peak = 0, total = 0;
    for (int i = 0; i < 4; ++i) {
        blend[i] = (1 - strength) * orig[i] + strength * phase * w[i];
        float a = fabsf(crealf(blend[i])), b = fabsf(cimagf(blend[i]));
        total += a+b;
        peak = fmaxf(peak, fmaxf(a,b));
    }
    float scale = fminf((CP_W_SUM - 4) / total, 127.f / peak);
    cp_mrc4_t c = {0};
    int br = 0, bi = 0;
    for (int i = 0; i < 4; ++i) {
        int x = c.W[2*i] = (int8_t)roundf(scale * crealf(blend[i]));
        int y = c.W[2*i+1] = (int8_t)roundf(-scale * cimagf(blend[i]));
        br += x-y;
        bi += x+y;
    }
    c.b[0] = (br*dc) >> 2;
    c.b[1] = (bi*dc) >> 2;
    tr_combine(&c, iq, n, stride, up, mixed);
    return 1;
}

static int tr_process(tr_state *t, const cp_mrc4_t *base, const uint32_t *iq, int n,
                      int stride, int dc, int up, uint8_t *mixed, float strength) {
    if (!(strength > 0) || !base->have || base->how != CP_W_SMOOTH || base->burst) {
        *t = (tr_state){0};
        return 0;
    }
    if (n < 512) return 0;
    int stationary = stable(&t->guard, base);
    covariance now = {0};
    int count = tr_observe(&now, iq, n, stride, dc);
    if (!count) {
        *t = (tr_state){0};
        return 0;
    }
    if (!t->age) {
        for (int i = 0; i < 4; ++i) t->axis[i] = base->W[2*i] - I * base->W[2*i+1];
        if (!tr_unit(t->axis)) return 0;
    }
    if (t->age < 48) ++t->age;
    float slow = 1.f/t->age, fast = fmaxf(.33f, slow);
    for (int i = 0; i < 4; ++i) for (int j = 0; j < 4; ++j) {
        t->slow.a[i][j] += slow * (now.a[i][j] - t->slow.a[i][j]);
        t->fast.a[i][j] += fast * (now.a[i][j] - t->fast.a[i][j]);
    }
    float noise[4];
    float signal = tr_fit(&t->slow, t->axis, noise);
    cf obs[4], recent[4];
    if (!stationary || signal < .15f || signal > .75f ||
        tr_measure(&t->fast, t->axis, noise, recent) < .94f ||
        tr_measure(&now, t->axis, noise, obs) < .80f) {
        t->uncertainty = 0;
        return 0;
    }
    /* Scalar covariance update in the tangent plane. Track sustained
     * changes faster than fluctuations consistent with estimation noise. */
    float measurement = (1 - signal) / (count * signal * signal);
    float motion = fmaxf(0, 1 - norm2(dot(t->axis, recent)) - .20f * measurement);
    float predicted = t->uncertainty + .00002f + .08f * motion;
    float gain = predicted / (predicted + measurement);
    cf w[4];
    for (int i = 0; i < 4; ++i) {
        cf last = t->uncertainty ? t->direction[i] : t->axis[i];
        t->direction[i] = last + gain * (obs[i] - last);
        w[i] = t->direction[i] / noise[i];
    }
    t->uncertainty = (1 - gain) * predicted;
    if (!tr_unit(w)) return 0;
    return tr_apply(base, w, strength, iq, n, stride, dc, up, mixed);
}

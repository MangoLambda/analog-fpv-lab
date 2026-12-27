// SPDX-License-Identifier: AGPL-3.0-or-later
/* Native PC reference. Fit a multichannel causal equalizer by regularized
 * Gauss-Newton steps on the normalized FM envelope. Reference channel
 * samples and simulator parameters are unavailable to this receiver. */
#pragma once
#include "../covmrc/stability.h"
#include <math.h>

enum { WF_DELAY = 16, WF_STEP = 16, WF_ROWS = (IQP_SMALL_N + WF_STEP-1)/WF_STEP };
typedef float wf_vec __attribute__((vector_size(16)));
typedef struct { wf_vec i, q; } wf_quad;
typedef struct { wf_quad x[WF_DELAY]; } wf_row;
typedef struct {
    wf_row weights;
    cf axis[4];
    wf_quad ring[2*WF_DELAY];
    float echo, noise;
    int head, trained, good;
} wf_state;

static inline float wf_sum(wf_vec v) {
    return (v[0]+v[1]) + (v[2]+v[3]);
}

static inline float wf_dot(const wf_row *a, const wf_row *b) {
    wf_vec s = {0};
    for (int i = 0; i < WF_DELAY; ++i)
        s += a->x[i].i*b->x[i].i + a->x[i].q*b->x[i].q;
    return wf_sum(s);
}

static inline void wf_add(wf_row *dst, const wf_row *src, float scale) {
    for (int i = 0; i < WF_DELAY; ++i) {
        dst->x[i].i += scale * src->x[i].i;
        dst->x[i].q += scale * src->x[i].q;
    }
}

static inline void wf_scale(wf_row *row, float scale) {
    for (int d = 0; d < WF_DELAY; ++d) {
        row->x[d].i *= scale;
        row->x[d].q *= scale;
    }
}

/* z is the current complex output. For the normalized envelope |z|²/P,
 * J contains 2 Re(conj(z) x)/P and -2 Im(conj(z) x)/P, corrected for
 * the change in mean power P. Solve
 *
 *     (J^T J + lambda I) step = J^T (1 - |z|²/P) - lambda weights
 *
 * by bounded conjugate gradients. This avoids a 128 x 128 inverse.
 * Regularization pulls ambiguous fits toward the direct CP result. */
static void wf_fit(wf_row *weights, wf_row *jac, const float *power, int n, float mean, float noise) {
    wf_row average = {0}, residual = {0};
    float lambda = n * (.12f + 3*noise);
    for (int k = 0; k < n; ++k) wf_add(&average, &jac[k], 1.f/n);
    for (int k = 0; k < n; ++k) {
        float ratio = power[k]/mean;
        wf_add(&jac[k], &average, -ratio);
        wf_add(&residual, &jac[k], 1-ratio);
    }
    wf_add(&residual, weights, -lambda);
    wf_row direction = residual;
    float energy = wf_dot(&residual, &residual);
    for (int it = 0; it < 4 && energy > 1e-7f; ++it) {
        wf_row action = {0};
        wf_add(&action, &direction, lambda);
        for (int k = 0; k < n; ++k) wf_add(&action, &jac[k], wf_dot(&jac[k], &direction));
        float curvature = wf_dot(&direction, &action);
        if (!(curvature > 0)) break;
        float step = energy / curvature;
        wf_add(weights, &direction, .24f * step);
        wf_add(&residual, &action, -step);
        float updated = wf_dot(&residual, &residual);
        wf_row next = residual;
        wf_add(&next, &direction, updated / energy);
        direction = next;
        energy = updated;
    }
    float p = wf_dot(weights, weights);
    if (p > .25f) wf_scale(weights, .5f/sqrtf(p));
}

static inline uint8_t wf_adc(float v) {
    int x = (int)(v + copysignf(.5f,v));
    return (uint8_t)(x < -128 ? -128 : x > 127 ? 127 : x);
}

static inline wf_quad wf_read(const uint32_t *p, int stride, int dc) {
    uint32_t x[2] = {p[0],p[1]};
    if (stride == 4) {
        x[0] = cp_shadd8(x[0], p[2]);
        x[1] = cp_shadd8(x[1], p[3]);
    }
    const int8_t *v = (const int8_t *)x;
    return (wf_quad){(wf_vec){v[0],v[2],v[4],v[6]} + .25f*dc,
                     (wf_vec){v[1],v[3],v[5],v[7]} + .25f*dc};
}

/* Common phase is arbitrary. Follow it, but reject a change of direction. */
static int wf_rotate(wf_state *s, const cp_mrc4_t *base, float inv) {
    cf u[4];
    for (int a = 0; a < 4; ++a) u[a] = inv*(base->W[2*a] + I*base->W[2*a+1]);
    cf phase = dot(s->axis, u);
    for (int a = 0; a < 4; ++a) s->axis[a] = u[a];
    if (!s->trained) return 1;
    float e = norm2(phase);
    if (e < .9f) return 0;
    phase /= sqrtf(e);
    for (int d = 0; d < WF_DELAY; ++d) {
        wf_quad b = s->weights.x[d];
        s->weights.x[d].i = crealf(phase)*b.i - cimagf(phase)*b.q;
        s->weights.x[d].q = crealf(phase)*b.q + cimagf(phase)*b.i;
    }
    return 1;
}

static int wf_process(wf_state *s, const cp_mrc4_t *base, const uint32_t *iq, int n, int stride,
                      int dc, int up, uint8_t *mixed, float strength) {
    if (n < 512 || n > (int)IQP_SMALL_N || !base->have || base->how != CP_W_SMOOTH ||
        base->burst || base->snr < 512) {
        *s = (wf_state){0};
        return 0;
    }
    /* Compare slowly varying envelope structure with short-term roughness
     * on the unchanged upstream IQ. Use that evidence on later pieces. */
    int learn = s->echo > .018f && s->echo > .5f*s->noise && s->noise < .09f;
    const int8_t *v = (const int8_t *)mixed;
    double sum = 0, cross = 0, rough = 0;
    int pairs = 0;
    for (int k = 6; k < n*2; k += 16) {
        double a = v[k]*v[k] + v[k+1]*v[k+1], b = v[k-6]*v[k-6] + v[k-5]*v[k-5];
        sum += a+b;
        cross += a*b;
        rough += (a-b)*(a-b);
        ++pairs;
    }
    double scale = 4.*pairs/(1+sum*sum);
    s->echo += .20f * (fminf(.4f, (float)(cross*scale-1)) - s->echo);
    s->noise += .20f * (fminf(.4f, (float)(.5*rough*scale)) - s->noise);
    if (!learn) {
        if (s->trained) *s = (wf_state){.echo=s->echo, .noise=s->noise};
        return 0;
    }
    float norm = 0;
    for (int i = 0; i < 8; ++i) norm += base->W[i]*base->W[i];
    norm = sqrtf(norm);
    if (!norm || !wf_rotate(s, base, 1/norm)) {
        *s = (wf_state){0};
        return 0;
    }
    int apply = s->good >= 2;
    float gain = norm * (1 << up)/256.f, inv = 1/gain;
    wf_row jac[WF_ROWS];
    float power[WF_ROWS];
    int rows = 0;
    double p = 0, q = 0, p4 = 0, q4 = 0, energy = 0;
    for (int k = 0; k < n; ++k) {
        int train = k >= WF_DELAY && !(k % WF_STEP);
        if (apply || train) {
            const wf_quad *past = s->ring + s->head;
            wf_vec re = {0}, im = {0};
            for (int d = 0; d < WF_DELAY; ++d) {
                wf_quad w = s->weights.x[d];
                re += w.i * past[d].i - w.q * past[d].q;
                im += w.q * past[d].i + w.i * past[d].q;
            }
            float du = wf_sum(re), dv = wf_sum(im);
            float a = v[2*k], b = v[2*k+1];
            if (apply) {
                mixed[2*k] = wf_adc(a + strength*gain*du);
                mixed[2*k+1] = wf_adc(b + strength*gain*dv);
            }
            if (train) {
                float x = a*inv, y = b*inv, i = x+du, r = y+dv;
                float pp = x*x+y*y, qq = i*i+r*r;
                p += pp; q += qq; p4 += pp*pp; q4 += qq*qq; energy += du*du+dv*dv;
                for (int d = 0; d < WF_DELAY; ++d) {
                    jac[rows].x[d].i = i * past[d].i + r * past[d].q;
                    jac[rows].x[d].q = r * past[d].i - i * past[d].q;
                }
                power[rows++] = qq;
            }
        }
        s->head = (s->head + WF_DELAY-1) % WF_DELAY;
        s->ring[s->head] = s->ring[s->head+WF_DELAY] = wf_read(iq+k*stride, stride, dc);
    }
    /* Hold out the whole current piece before updating the model. */
    if (p < 16*rows || q < .6*p || q > 1.5*p || energy > .25*p || q4*rows > 1.65*q*q) {
        *s = (wf_state){0};
        return apply;
    }
    double original = p4*rows/(p*p)-1, candidate = q4*rows/(q*q)-1;
    if (candidate+.002 < .93*original) {
        if (s->good < 2) ++s->good;
    } else s->good = 0;
    float mean = (float)(q/rows);
    for (int k = 0; k < rows; ++k) wf_scale(&jac[k], 2/mean);
    wf_fit(&s->weights, jac, power, rows, mean, s->noise);
    s->trained = 1;
    return apply;
}

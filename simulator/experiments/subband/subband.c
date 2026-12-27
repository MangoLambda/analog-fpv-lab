// SPDX-License-Identifier: AGPL-3.0-or-later
/* Subband MMSE against a blind FM envelope target. Only the estimator
 * uses transforms. The output path is a direct causal convolution. */
#include "experiment.h"
/* Use the covariance helpers and loaded solve without the spatial trial. */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../covmrc/spatial.h"
#pragma GCC diagnostic pop

enum { SB_N = 32, SB_TAPS = 16 };
typedef float sb_vec __attribute__((vector_size(16)));
typedef struct { sb_vec i, q; } sb_quad;
typedef struct {
    covariance r[SB_N];
    cf d[SB_N][4], axis[4];
    sb_quad fir[SB_TAPS], ring[2*SB_TAPS];
    float echo, noise;
    unsigned age, good, head;
} sb_state;

static sb_state sb;
static stability sb_guard;
static cf sb_root[SB_N];
static float sb_window[SB_N];

void array_reset(int pal, int bandwidth_mhz) {
    (void)pal;
    (void)bandwidth_mhz;
    sb_guard = (stability){0};
    sb = (sb_state){0};
    for (int i = 0; i < SB_N; ++i) {
        float angle = -6.28318530718f * i / SB_N;
        sb_root[i] = cosf(angle) + I*sinf(angle);
        sb_window[i] = .65f - .35f*cosf(angle);
    }
}

static void sb_fft(cf x[SB_N]) {
    for (unsigned i = 1, j = 0; i < SB_N; ++i) {
        unsigned bit = SB_N/2;
        while (j & bit) { j ^= bit; bit >>= 1; }
        j ^= bit;
        if (j > i) { cf t = x[i]; x[i] = x[j]; x[j] = t; }
    }
    for (int h = 1; h < SB_N; h *= 2)
        for (int i = 0; i < SB_N; i += 2*h)
            for (int j = 0; j < h; ++j) {
                cf a = x[i+j], b = x[i+j+h] * sb_root[j*(SB_N/2/h)];
                x[i+j] = a+b;
                x[i+j+h] = a-b;
            }
}

/* Sparse spectral observations from a completed piece. Estimate the
 * correction to #49, keeping that direct path intact. Project y onto a
 * circle of radius E|y|²/E|y|, so a pure rescaling of y cannot help. */
static int sb_train(const uint32_t *iq, const int8_t *y, int n, int stride, int dc,
                    float inv, float radius, cf rotation) {
    covariance block[SB_N] = {0};
    cf cross[SB_N][4] = {{0}};
    float power = 0;
    for (int k = 0; k+SB_N <= n; k += 8*SB_N) {
        cf x[5][SB_N];
        for (int j = 0; j < SB_N; ++j) {
            cf arms[4];
            read_arms(iq+(k+j)*stride, stride, dc, arms);
            for (int a = 0; a < 4; ++a) x[a][j] = arms[a] * sb_window[j];
            cf z = (y[2*(k+j)] + I*y[2*(k+j)+1]) * inv;
            float factor = radius / fmaxf(.25f*radius, sqrtf(norm2(z))) - 1;
            x[4][j] = z * (factor*sb_window[j]);
        }
        for (int a = 0; a < 5; ++a) sb_fft(x[a]);
        for (int f = 0; f < SB_N; ++f) {
            cf arm[4];
            for (int a = 0; a < 4; ++a) {
                arm[a] = x[a][f];
                power += norm2(arm[a]);
                cross[f][a] += arm[a] * conjf(x[4][f]);
            }
            accumulate(block+f, arm);
        }
    }
    if (!(power > 1)) return 0;
    float alpha = 1.f / (sb.age < 8 ? ++sb.age : 8);
    float scale = SB_N / power;
    cf response[4][SB_N];
    for (int f = 0; f < SB_N; ++f) {
        float trace = 0;
        for (int a = 0; a < 4; ++a) {
            sb.d[f][a] = (1-alpha)*conjf(rotation)*sb.d[f][a] + (alpha*scale)*cross[f][a];
            for (int b = 0; b <= a; ++b) {
                cf *p = &sb.r[f].a[a][b];
                *p += alpha * (block[f].a[a][b] * scale - *p);
            }
            trace += crealf(sb.r[f].a[a][a]);
        }
        /* Floor the load even in bins that have little incident energy. */
        cf w[4];
        if (!loaded(sb.r+f, .025f + .02f*trace, sb.d[f], w)) return 0;
        for (int a = 0; a < 4; ++a) response[a][f] = w[a];
    }
    /* The solution predicts w^H X. IFFT(conj(w)) = conj(FFT(w))/N.
     * Retain delays 0..15 only and discard all negative-time terms. */
    float norm = 0;
    for (int a = 0; a < 4; ++a) {
        sb_fft(response[a]);
        for (int j = 0; j < SB_TAPS; ++j) {
            cf h = conjf(response[a][j]) * (1.6f/SB_N);
            sb.fir[j].i[a] = crealf(h);
            sb.fir[j].q[a] = cimagf(h);
            norm += norm2(h);
        }
    }
    return norm <= .25f;
}

static uint8_t sb_adc(float v) {
    int x = (int)(v + copysignf(.5f,v));
    return (uint8_t)(x < -128 ? -128 : x > 127 ? 127 : x);
}

static int sb_run(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    const int8_t *v = (const int8_t *)mixed;
    float total = 0, amplitude = 0, cross = 0, diff = 0;
    int count = 0;
    for (int j = 6; j < 2*n; j += 16) {
        float a = v[j]*v[j]+v[j+1]*v[j+1], b = v[j-6]*v[j-6]+v[j-5]*v[j-5];
        total += a+b;
        amplitude += sqrtf(a)+sqrtf(b);
        cross += a*b;
        diff += (a-b)*(a-b);
        ++count;
    }
    int train = sb.echo > .015f && sb.noise < .085f && sb.echo > .55f*sb.noise;
    float f = 4*count/(1+total*total);
    sb.echo += .2f*(fminf(.5f, cross*f-1)-sb.echo);
    sb.noise += .2f*(fminf(.5f, .5f*diff*f)-sb.noise);
    if (!train) {
        if (sb.age) sb = (sb_state){.echo=sb.echo, .noise=sb.noise};
        return 0;
    }
    cf axis[4];
    for (int a = 0; a < 4; ++a) axis[a] = base->W[2*a] + I*base->W[2*a+1];
    float norm = sqrtf(crealf(dot(axis, axis)));
    if (!(norm > 0)) return -1;
    for (int a = 0; a < 4; ++a) axis[a] /= norm;
    cf rotation = sb.age ? dot(sb.axis, axis) : 1;
    if (norm2(rotation) < .89f) return -1;
    rotation /= sqrtf(norm2(rotation));
    for (int a = 0; a < 4; ++a) sb.axis[a] = axis[a];

    /* Freeze the preceding solution before observing this piece. */
    sb_quad frozen[SB_TAPS];
    for (int d = 0; d < SB_TAPS; ++d) {
        sb_quad w = sb.fir[d];
        frozen[d].i = crealf(rotation)*w.i - cimagf(rotation)*w.q;
        frozen[d].q = crealf(rotation)*w.q + cimagf(rotation)*w.i;
    }
    float gain = norm * (1 << up) / 256.f;
    int apply = sb.good >= 2;
    /* Read the original CP signal before overwriting any output. Neither
     * this fit nor its success can influence the current convolution. */
    int fitted = amplitude > 0 && sb_train(iq, v, n, stride, dc, 1/gain, total/(amplitude*gain), rotation);
    double p = 0, q = 0, p4 = 0, q4 = 0;
    for (int k = 0; k < n; ++k, iq += stride) {
        uint32_t x[2] = {iq[0],iq[1]};
        if (stride == 4) {
            x[0] = cp_shadd8(x[0],iq[2]);
            x[1] = cp_shadd8(x[1],iq[3]);
        }
        const int8_t *z = (const int8_t *)x;
        sb_quad here = {(sb_vec){z[0],z[2],z[4],z[6]} + dc*.25f,
                        (sb_vec){z[1],z[3],z[5],z[7]} + dc*.25f};
        sb.head = (sb.head+SB_TAPS-1) % SB_TAPS;
        sb.ring[sb.head] = sb.ring[sb.head+SB_TAPS] = here;
        if (!apply && k%4) continue;
        sb_vec i = {0}, r = {0};
        for (int d = 0; d < SB_TAPS; ++d) {
            sb_quad h = frozen[d], u = sb.ring[sb.head+d];
            i += h.i*u.i - h.q*u.q;
            r += h.q*u.i + h.i*u.q;
        }
        float di = gain * (i[0]+i[1]+i[2]+i[3]), dq = gain * (r[0]+r[1]+r[2]+r[3]);
        float a = v[2*k], b = v[2*k+1];
        if (!(k%4)) {
            float pp = a*a+b*b, qq = (a+di)*(a+di)+(b+dq)*(b+dq);
            p += pp; q += qq; p4 += pp*pp; q4 += qq*qq;
        }
        if (apply) {
            mixed[2*k] = sb_adc(a+strength*di);
            mixed[2*k+1] = sb_adc(b+strength*dq);
        }
    }
    int m = (n+3)/4;
    if (p > 0 && q > .65*p && q < 1.4*p && q4*m/(q*q)-1+.001 < .95*(p4*m/(p*p)-1)) {
        if (sb.good < 2) ++sb.good;
    } else sb.good = 0;
    if (!fitted) sb = (sb_state){0};
    return apply;
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    if (strength > 0 && base->have && base->how == CP_W_SMOOTH && !base->burst &&
        n >= 512 && stable(&sb_guard, base)) {
        int rc = sb_run(base, iq, n, stride, dc, up, mixed, strength);
        if (rc >= 0) return rc;
    }
    sb = (sb_state){0};
    return 0;
}

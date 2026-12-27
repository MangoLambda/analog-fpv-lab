// SPDX-License-Identifier: AGPL-3.0-or-later
/* Causal frequency-selective combining for constant-envelope FM.
 * Keep the receiver's direct coefficient on every antenna. A separate
 * complex FIR per arm supplies a bounded, delayed correction. */
#pragma once
#include <math.h>
#include <string.h>

enum { FS_LAGS = 8 };
typedef struct { float i, q; } fs_iq;
/* Native GCC / Clang vectors. Each lane always belongs to the same
 * antenna. Only reduce across the four lanes after summing all taps. */
typedef float fs_vec __attribute__((vector_size(16)));
typedef struct { fs_vec i, q; } fs_quad;

static struct {
    fs_iq previous[4], anchor[4][4];
    fs_quad taps[FS_LAGS], past[2 * FS_LAGS];
    int stride, dc, head, qualified, anchors, slot;
    float echo, noise, confidence;
    int age;
} fs;

static void fs_reset(void) {
    memset(&fs, 0, sizeof fs);
}

static inline float fs_power(fs_iq z) {
    return z.i * z.i + z.q * z.q;
}

static inline fs_iq fs_cross(fs_iq x, fs_iq y) {
    return (fs_iq){x.i * y.i + x.q * y.q, x.q * y.i - x.i * y.q};
}

static inline uint8_t fs_adc(float v) {
    int u = (int)(v + copysignf(.5f, v));
    return (uint8_t)(u < -128 ? -128 : u > 127 ? 127 : u);
}

/* White receiver noise shakes the envelope independently at different
 * samples. Multipath often leaves slower, correlated changes in power.
 * A lag of three skips the strongest narrow-channel noise correlation.
 * Only use this observation to admit future pieces. */
static void fs_observe(const int8_t *iq, int n) {
    double total = 0, cross = 0, rough = 0;
    int count = 0;
    for (int j = 6; j < 2*n; j += 16) {
        double a = iq[j]*iq[j] + iq[j+1]*iq[j+1];
        double b = iq[j-6]*iq[j-6] + iq[j-5]*iq[j-5];
        total += a + b;
        cross += a*b;
        rough += (a-b)*(a-b);
        ++count;
    }
    double mean = total / (2 * count);
    double scale = 1. / (1 + count * mean * mean);
    float echo = (float)(cross * scale - 1);
    float noise = (float)(.5 * rough * scale);
    fs.echo += .25f * (fminf(echo, .4f) - fs.echo);
    fs.noise += .25f * (fminf(noise, .4f) - fs.noise);
    if (fs.age < 6) ++fs.age;
}

/* Tap units are relative to the L2 norm of the direct weights. Follow
 * their common phase and reject abrupt changes in spatial orientation. */
static int fs_align(const cp_mrc4_t *base, float inv) {
    fs_iq alignment = {0}, slow = {0};
    for (int a = 0; a < 4; ++a) {
        fs_iq w = {base->W[2*a] * inv, base->W[2*a+1] * inv};
        fs_iq d = fs_cross(w, fs.previous[a]);
        fs_iq old = fs_cross(w, fs.anchor[fs.slot][a]);
        alignment.i += d.i;
        alignment.q += d.q;
        slow.i += old.i;
        slow.q += old.q;
        fs.previous[a] = w;
        fs.anchor[fs.slot][a] = w;
    }
    fs.slot = (fs.slot + 1) % 4;
    /* Also veto a smooth rotation that gets far enough over the training
     * interval to make the early gradients obsolete. */
    if (fs.anchors < 4) ++fs.anchors;
    else if (fs_power(slow) < .85f) return 0;
    if (!fs.stride) return 1;
    float p = fs_power(alignment);
    if (p < .85f) return 0;
    float scale = 1 / sqrtf(p);
    alignment.i *= scale;
    alignment.q *= scale;
    for (int d = 0; d < FS_LAGS; ++d) {
        fs_quad w = fs.taps[d];
        fs.taps[d].i = w.i * alignment.i - w.q * alignment.q;
        fs.taps[d].q = w.q * alignment.i + w.i * alignment.q;
    }
    return 1;
}

static int fs_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc, int up,
                  uint8_t *mixed, float strength) {
    if (!(strength > 0) || n < 384 || !base->have || base->how != CP_W_SMOOTH ||
        base->burst || base->snr < 384 || (fs.stride && (stride != fs.stride || dc != fs.dc))) {
        fs_reset();
        return 0;
    }
    int train = fs.age >= 6 && fs.echo > .025f && fs.echo > fs.noise && fs.noise < .1f;
    /* Sporadic echo detections can train on receiver noise. Require
     * sustained evidence, without holding the current block. */
    int convincing = train && fs.echo > 1.5f * fs.noise && fs.noise < .065f;
    fs.confidence += (convincing - fs.confidence) * (1.f / 16);
    train = train && fs.confidence >= .55f;
    fs_observe((const int8_t *)mixed, n);
    if (!train) {
        if (fs.stride) {
            memset(fs.past, 0, sizeof fs.past);
            memset(fs.taps, 0, sizeof fs.taps);
            fs.qualified = fs.stride = fs.anchors = 0;
        }
        return 0;
    }
    float norm2 = 0;
    for (int i = 0; i < 8; ++i) norm2 += base->W[i] * base->W[i];
    float norm = sqrtf(norm2);
    if (!norm2 || !fs_align(base, 1 / norm)) {
        fs_reset();
        return 0;
    }
    fs.stride = stride;
    fs.dc = dc;
    /* Qualification only observes previous pieces. Within this piece
     * the candidate coefficients are fixed, including on the first sample. */
    int apply = fs.qualified >= 2 && fs.anchors == 4;
    const float gain = norm * (1 << up) / 256.f, inv = 1 / gain;
    fs_quad g1[FS_LAGS] = {0}, g3[FS_LAGS] = {0};
    double p = 0, q = 0, p4 = 0, q4 = 0, residual = 0;
    int count = 0;
    for (int k = 0; k < n; ++k, iq += stride) {
        uint32_t x[2] = {iq[0], iq[1]};
        if (stride == 4) {
            x[0] = cp_shadd8(x[0], iq[2]);
            x[1] = cp_shadd8(x[1], iq[3]);
        }
        const int8_t *v = (const int8_t *)x;
        int vi = (int8_t)mixed[2*k], vq = (int8_t)mixed[2*k+1];
        fs_iq direct = {vi * inv, vq * inv}, correction = {0};
        const fs_quad *lag = fs.past + fs.head;
        if (apply || !(k & 3)) {
            fs_vec re = {0}, im = {0};
            for (int d = 0; d < FS_LAGS; ++d) {
                fs_quad w = fs.taps[d];
                re += w.i * lag[d].i - w.q * lag[d].q;
                im += w.q * lag[d].i + w.i * lag[d].q;
            }
            for (int a = 0; a < 4; ++a) {
                correction.i += re[a];
                correction.q += im[a];
            }
        }
        if (apply) {
            mixed[2*k]   = fs_adc(vi + correction.i * (strength * gain));
            mixed[2*k+1] = fs_adc(vq + correction.q * (strength * gain));
        }
        /* Accumulate the two terms of the normalized constant-modulus
         * gradient sparsely. A piece trains coefficients for the next one. */
        if (!(k & 3)) {
            fs_iq z = {direct.i + correction.i, direct.q + correction.q};
            float pp = fs_power(direct), qq = fs_power(z);
            p += pp; q += qq;
            p4 += pp * pp; q4 += qq * qq;
            residual += fs_power(correction);
            ++count;
            for (int d = 0; d < FS_LAGS; ++d) {
                fs_vec ti = z.i * lag[d].i + z.q * lag[d].q;
                fs_vec tq = z.q * lag[d].i - z.i * lag[d].q;
                g1[d].i += ti; g1[d].q += tq;
                g3[d].i += qq * ti; g3[d].q += qq * tq;
            }
        }
        fs.head = (fs.head + FS_LAGS - 1) % FS_LAGS;
        /* Mirrored history keeps the eight past samples contiguous. */
        fs_quad latest = {(fs_vec){v[0],v[2],v[4],v[6]} + dc * .25f,
                          (fs_vec){v[1],v[3],v[5],v[7]} + dc * .25f};
        fs.past[fs.head] = fs.past[fs.head + FS_LAGS] = latest;
    }
    /* Compare normalized envelope variance, invariant to gain. Reject
     * noise, deep nulls, large corrections and insufficient improvement. */
    if (p < 16 * count || q < .6 * p || q > 1.5 * p || residual > .25 * p ||
        p4 * count > 1.75 * p * p || q4 * count > 1.8 * q * q) {
        fs_reset();
        return apply;
    }
    double flat = p4 * count / (p*p) - 1, selective = q4 * count / (q*q) - 1;
    if (flat > .02 && selective + .004 < .9 * flat) {
        if (fs.qualified < 2) ++fs.qualified;
    } else {
        fs.qualified = 0;
    }
    /* Gradient of E|z|^4 / E|z|^2 squared. Leakage regularizes weak
     * evidence and the coefficient norm bounds delayed noise gain. */
    float step = (float)(.16 * count / (q*q)), target = (float)(q4 / q), power = 0;
    for (int j = 0; j < FS_LAGS; ++j) {
        fs.taps[j].i = .985f * fs.taps[j].i - step * (g3[j].i - target * g1[j].i);
        fs.taps[j].q = .985f * fs.taps[j].q - step * (g3[j].q - target * g1[j].q);
        fs_vec e = fs.taps[j].i * fs.taps[j].i + fs.taps[j].q * fs.taps[j].q;
        for (int a = 0; a < 4; ++a) power += e[a];
    }
    if (power > .25f) {
        float limit = .5f / sqrtf(power);
        for (int j = 0; j < FS_LAGS; ++j) {
            fs.taps[j].i *= limit;
            fs.taps[j].q *= limit;
        }
    }
    return apply;
}

// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../covmrc/spatial.h"
#pragma GCC diagnostic pop
#include "kernel.h"
#include "../fmguard/guard.h"

/* Ablate corrections without changing the estimator inputs or #49's state. */
#ifndef UNIFIED_MASK
#define UNIFIED_MASK 14
#endif
enum { FIT = 1, SELECTIVE = 2, NULLING = 4, WIENER = 8, MOTION = 16 };
static struct {
    stability fast, slow;
    unsigned age;
    int coherent, pal, wide, stride, repair;
    float snr, mean, concentration, echo, support;
    uint32_t past[4*DELAY], metrics;
} rx;

static uint32_t unified_metrics(void) { return rx.metrics; }

static void unified_reset(int pal, int bandwidth_mhz) {
    memset(&rx, 0, sizeof rx);
    fm_guard_reset();
    rx.pal = pal;
    rx.wide = bandwidth_mhz == 20;
}

/* Qualify without delaying #49. Direction projectors ignore common carrier
 * rotation. The slower history catches brief coherence in moving paths. */
static int stationary(const cp_mrc4_t *base) {
    if (!rx.age) rx.mean = rx.snr = base->snr;
    rx.snr += (base->snr-rx.snr)/32;
    rx.mean += (rx.snr-rx.mean)/256;
    if (!(rx.age++ & 7)) {
        stable(&rx.slow, base);
        float power = 0;
        for (int a = 0; a < 4; ++a)
            for (int b = 0; b <= a; ++b)
                power += (a == b ? 1 : 2)*norm2(rx.slow.history.a[a][b]);
        rx.concentration = power;
        rx.coherent = rx.slow.blocks >= 40 && power > .65f;
    }
    return stable(&rx.fast, base) && rx.coherent &&
           rx.snr > .72f*rx.mean && rx.snr < 1.4f*rx.mean;
}

typedef struct { cf now[4], lag[4]; } weights;
typedef struct {
    covariance edge, full, centre;
    cf plus[4], minus[4], unit[4], raw[4];
    float power, envelope;
} observations;

/* All fits share one scan of the four raw arms. The two complementary
 * channels estimate the spatial response by correlation against the
 * corresponding #49 reference. No training waveform is supplied. */
static void observe(observations *o, const uint32_t *iq, int n, int stride, int dc, const cf ref[4]) {
    for (int k = DELAY; k < n; k+=32) {
        cf x[4], t[4], y[4], low[4], high[4];
        read_arms(iq+k*stride,stride,dc,x);
        read_arms(iq+(k-1)*stride,stride,dc,t);
        read_arms(iq+(k-DELAY)*stride,stride,dc,y);
        cf z = dot(ref,x), r = dot(ref,y);
        float magnitude = sqrtf(norm2(z));
        cf phase = conjf(z)/fmaxf(1,magnitude);
        o->power += norm2(z);
        o->envelope += magnitude;
        for (int a = 0; a < 4; ++a) {
            low[a] = x[a]+y[a]+2*t[a];
            high[a] = x[a]+y[a]-2*t[a];
            o->plus[a] += (x[a]+y[a])*conjf(z+r);
            o->minus[a] += (x[a]-y[a])*conjf(z-r);
            o->unit[a] += x[a]*phase;
            o->raw[a] += x[a]*conjf(z);
        }
        accumulate(&o->full,x);
        accumulate(&o->centre,low);
        accumulate(&o->edge,high);
    }
}

static float trace(const covariance *r) {
    float t = 0;
    for (int i = 0; i < 4; ++i) t += crealf(r->a[i][i]);
    return t;
}

/* Unit response along #49 keeps all three corrections in its phase frame.
 * A near-orthogonal or ill-conditioned fit cannot qualify. */
static int align(cf w[4], const cf ref[4]) {
    cf g = dot(ref,w);
    if (!(norm2(g) > .30f*crealf(dot(w,w)))) return 0;
    cf inv = conjf(g)/norm2(g);
    for (int a = 0; a < 4; ++a) w[a] *= inv;
    return 1;
}

static int estimate(observations *o, const cf ref[4], weights *fs, cf mv[4], cf mm[4], float *spatial) {
    if (!(o->power > 16 && o->envelope > 0) || !align(o->plus,ref) || !align(o->minus,ref)) return 0;
    for (int a = 0; a < 4; ++a) {
        fs->now[a] = .5f*(o->plus[a]+o->minus[a]) - ref[a];
        fs->lag[a] = .5f*(o->plus[a]-o->minus[a]);
    }

    /* MMSE estimates the residual to a blind constant-envelope target,
     * with radius chosen to make the residual orthogonal to #49.
     * Solve (Rxx + lambda I) w = E[x conj(target - z)]. */
    cf cross[4];
    float radius = o->power/o->envelope;
    for (int a = 0; a < 4; ++a) cross[a] = radius*o->unit[a] - o->raw[a];
    if (!loaded(&o->full,.035f*trace(&o->full),cross,mm)) return 0;

    /* Loaded MVDR uses centre steering and edge interference covariance.
     * The loaded solution is proportional to R_edge^-1 d. */
    cf d[4], jammer[4];
    float low, high;
    float core = dominant(&o->centre,d,&low);
    float edge = dominant(&o->edge,jammer,&high);
    if (core <= 0 || edge <= 0 || !loaded(&o->edge,.035f*high,d,mv)) return 0;
    float overlap = norm2(dot(d,jammer));
    *spatial = core >= .48f && edge >= .57f && high > .15f*low && correlated(&o->edge)
               && overlap > .01f && overlap < .68f && agreement(&rx.fast,d) >= .80f && align(mv,ref);
    for (int a = 0; a < 4; ++a) mv[a] = *spatial ? mv[a]-ref[a] : 0;
    return 1;
}

/* Out-of-fit observations half a stride away from the training points.
 * Check both gain and normalized FM envelope dispersion. All observations
 * are inside the current piece already required by cp_mrc4_run. */
static int improves(const uint32_t *iq, int n, int stride, int dc, const cf ref[4],
                    const weights *w, float margin) {
    float p = 0, q = 0, p4 = 0, q4 = 0;
    int count = 0;
    for (int k = DELAY+16; k < n; k+=32) {
        cf x[4], t[4];
        read_arms(iq+k*stride,stride,dc,x);
        read_arms(iq+(k-DELAY)*stride,stride,dc,t);
        float a = norm2(dot(ref,x)), b = norm2(dot(w->now,x)+dot(w->lag,t));
        p += a; q += b; p4 += a*a; q4 += b*b;
        ++count;
    }
    if (!(p > 16*count && q > .62f*p && q < 1.40f*p)) return 0;
    float original = p4*count/(p*p)-1, candidate = q4*count/(q*q)-1;
    return candidate + .001f < (1-margin)*original;
}

/* Three-sample envelope correlation distinguishes coherent short echoes
 * from uncorrelated noise and high-delay energy our two taps cannot fit.
 * Exclude edge bursts from the slow estimate. */
static float echo_score(const uint8_t *mixed, int n) {
    const int8_t *p = (const int8_t *)mixed;
    float total = 0, square = 0, diff = 0;
    int count = 0;
    for (int k = 6; k < 2*n; k+=32) {
        float x = p[k]*p[k]+p[k+1]*p[k+1], y = p[k-6]*p[k-6]+p[k-5]*p[k-5];
        total += x+y;
        square += x*x+y*y;
        diff += (x-y)*(x-y);
        ++count;
    }
    return 1-diff/fmaxf(1,square-total*total/(2*count));
}

/* Count only terms that survive the output precision. The metrics refer
 * to contributions to the filter, independent of displayed pixel changes. */
static int contributes(const cf sum[4], const cf delta[4], float amount, float scale) {
    if (amount == 0) return 0;
    for (int a = 0; a < 4; ++a) {
        cf rest = sum[a]-amount*delta[a];
        if (lrintf(crealf(rest)*scale) != lrintf(crealf(sum[a])*scale) ||
            lrintf(cimagf(rest)*scale) != lrintf(cimagf(sum[a])*scale)) return 1;
    }
    return 0;
}

static int combine(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                   int up, uint8_t *mixed, float strength) {
    cf ref[4];
    for (int a = 0; a < 4; ++a) ref[a] = base->W[2*a] - I*base->W[2*a+1];
    float norm = sqrtf(crealf(dot(ref,ref)));
    if (!(norm > 0)) return 0;
    for (int a = 0; a < 4; ++a) ref[a] /= norm;
    if (agreement(&rx.fast,ref) < .80f) {
        rx.metrics = MOTION;
        return 0;
    }
    int edge = suspect_edge(mixed,n);
    if (!edge) rx.echo += (echo_score(mixed,n)-rx.echo)/32;
    /* A briefly correlated envelope also occurs in long echoes and
     * moving reflections. Require repeat observations before applying
     * the short two-band filter. The unmodified stream never waits. */
    int short_echo = rx.echo > .59f && rx.snr > 2400;
    rx.support += (float)short_echo/128;
    int echo = short_echo && rx.support > .42f;
    if (!echo && !(edge && rx.concentration > .93f)) return 0;
    if (rx.pal && !edge) return 0;
    observations o = {0};
    weights fs, sum;
    cf mv[4], mm[4];
    float spatial;
    observe(&o,iq,n,stride,dc,ref);
    if (!estimate(&o,ref,&fs,mv,mm,&spatial)) return 0;
    rx.metrics = FIT;
    int burst = spatial && edge;
    float spread = crealf(dot(fs.lag,fs.lag));
    float f = burst ? .14f : .18f, v = burst ? .80f : 0, m = burst ? .46f : 1.45f;
    if (!(spread > .003f && spread < .60f)) f = 0;
    if (!burst && (!echo || !f || crealf(dot(mm,mm)) < .24f*crealf(dot(fs.now,fs.now)))) return 0;
    /* Protect vertical acquisition on the narrower PAL path. This is a
     * training horizon only. #49 continues through every output interval. */
    if (rx.pal && (!burst || (!rx.wide && rx.age < 2048))) return 0;
    if (!(UNIFIED_MASK & SELECTIVE)) f = 0;
    if (!(UNIFIED_MASK & NULLING)) v = 0;
    if (!(UNIFIED_MASK & WIENER)) m = 0;
    float scale = strength * (rx.pal ? .55f : rx.wide || !burst ? 1.f : .60f);
    for (int a = 0; a < 4; ++a) {
        sum.now[a] = ref[a] + scale*(f*fs.now[a]+v*mv[a]+m*mm[a]);
        sum.lag[a] = scale*f*fs.lag[a];
    }
    if (crealf(dot(sum.now,sum.now)+dot(sum.lag,sum.lag)) > 2.f ||
        !improves(iq,n,stride,dc,ref,&sum,rx.pal ? .12f : burst ? .03f : .07f)) return 0;
    packed_tap now = pack_tap(sum.now,norm*UNIT,dc), lag = pack_tap(sum.lag,norm*UNIT,dc);
    if (contributes(sum.lag,fs.lag,scale*f,norm*UNIT) ||
        contributes(sum.now,fs.now,scale*f,norm*UNIT)) rx.metrics |= SELECTIVE;
    if (contributes(sum.now,mv,scale*v,norm*UNIT)) rx.metrics |= NULLING;
    if (contributes(sum.now,mm,scale*m,norm*UNIT)) rx.metrics |= WIENER;
    if (rx.metrics == FIT) return 0;
    emit(&now,&lag,iq,rx.past,n,stride,up,mixed);
    return 1;
}

static int unified_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    rx.metrics = 0;
    rx.repair = 0;
    if (!(strength > 0) || (stride != 2 && stride != 4)) {
        unified_reset(rx.pal,rx.wide ? 20 : 10);
        return 0;
    }
    /* A short replay tail is not a gap. Invalidate the two-sample
     * history but retain the phase origin and direction estimates. */
    if (n < DELAY) {
        rx.stride = 0;
        return 0;
    }
    int changed = 0;
    rx.support *= 127.f/128;
    if (!stationary(base)) rx.metrics = MOTION;
    else if (rx.stride == stride && n >= 512 && rx.snr >= 700 && rx.snr < 48000)
        changed = combine(base,iq,n,stride,dc,up,mixed,strength);
    rx.repair = !rx.pal && !changed && !(rx.metrics & MOTION) && rx.snr > 1536 &&
                rx.snr < 48000 && rx.concentration > .96f;
    memcpy(rx.past,iq+(n-DELAY)*stride,DELAY*stride*sizeof *iq);
    rx.stride = stride;
    return changed;
}

/* After an impulse repair, keep the phase origin across bypass so that
 * resuming ordinary FM increments does not introduce another impulse. */
static int unified_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    if (rx.repair) return fm_guard_process(mixed,phase,n,strength);
    uint8_t angle = fm_guard.rotation;
    fm_guard_reset();
    fm_guard.rotation = angle;
    if (angle)
        for (int k = 0; k < n; ++k) phase[k] += angle;
    return 0;
}

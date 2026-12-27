// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "../unified/engine.h"
#include "../../../mod/view/phase16.h"
#include "detail.h"
#include "sync.h"

enum { WINDOW = 24, GROUP = 4, ARM_GROUP = 16, TRACK = 1, RESTORE = 2, WEAK = 4, DEEP = 8 };
/* The ablation runner removes one contribution at a time. */
#ifndef RESCUE_OMIT
#define RESCUE_OMIT 0
#endif
enum { NO_ARM_VOTE = 1, NO_FM = 2, NO_ROWS = 3, NO_SYNC = 4 };
static struct {
    float cosine[WINDOW], sine[WINDOW], tip_cos, tip_sin;
    float arms[(IQP_SMALL_N + ARM_GROUP-1) / ARM_GROUP];
    int8_t lag[IQP_SMALL_N];
    uint8_t weight[(IQP_SMALL_N + GROUP-1) / GROUP];
    uint8_t previous, rotation, flags;
    int mix, tip, moving;
} fm;

uint32_t array_metrics(void) {
    return unified_metrics() | (fm.mix ? 32 : 0) | (array_flags() & TRACK ? 64 : 0)
                             | (array_flags() & RESTORE ? 128 : 0);
}
uint8_t array_flags(void) {
    if (RESCUE_OMIT == NO_SYNC) return fm.flags & ~TRACK;
    if (RESCUE_OMIT == NO_ROWS) return fm.flags & TRACK;
    return fm.flags;
}

void array_reset(int pal, int bandwidth_mhz) {
    unified_reset(pal, bandwidth_mhz);
    memset(&fm, 0, sizeof fm);
    /* Nominal negative sync deviation, in radians per 15.36 MS/s sample.
     * The detector tolerates small offsets. Off-frequency pulses receive
     * less weight. No timing or field position is supplied by the source. */
    float omega = pal ? 1.24f : 1.20f;
    for (int j = 0; j < WINDOW; ++j) {
        fm.cosine[j] = cosf(j * omega);
        fm.sine[j] = sinf(j * omega);
    }
    fm.tip_cos = cosf(2 * omega);
    fm.tip_sin = sinf(2 * omega);
}

/* Uncombined FM evidence. The two-sample rotation on each arm cancels
 * unknown spatial phase. Pool energies so a weak arm cannot cast a full
 * vote. This only modulates the likelihood of an observed sync tone. */
static void arm_evidence(const uint32_t *iq, int n, int stride, int dc) {
    for (int start = 0; start < n; start += ARM_GROUP) {
        float r = 0, s = 0, p = 1;
        for (int j = start; j + 2 < n && j < start + ARM_GROUP; j += 4) {
            cf x[4], y[4];
            read_arms(iq + j*stride, stride, dc, x);
            read_arms(iq + (j+2)*stride, stride, dc, y);
            for (int a=0; a<4; ++a) {
                r += crealf(x[a])*crealf(y[a]) + cimagf(x[a])*cimagf(y[a]);
                s += cimagf(x[a])*crealf(y[a]) - crealf(x[a])*cimagf(y[a]);
                p += norm2(x[a]) + norm2(y[a]);
            }
        }
        fm.arms[start / ARM_GROUP] = 2*(r*fm.tip_cos + s*fm.tip_sin) / p;
    }
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    int changed = unified_process(base, iq, n, stride, dc, up, mixed, strength);
    fm.flags = 0;
    fm.mix = 0;
    if (!(strength > 0) || n < 128 || n > (int)IQP_SMALL_N || (stride != 2 && stride != 4) ||
        rx.snr >= 48000 || !rx.age) return changed;
    /* A sudden direction change can precede the two smoothed power
     * estimates. Test #49's current steering against its spatial history
     * before admitting a weak packet. Do not hold the output to qualify. */
    cf direction[4];
    for (int a = 0; a < 4; ++a) direction[a] = base->W[2*a] - I*base->W[2*a+1];
    float energy = crealf(dot(direction,direction));
    if (rx.slow.blocks >= 40 && (!(energy > 0) || agreement(&rx.slow,direction) < .41f*energy ||
        base->snr > 3.f*rx.mean)) fm.moving = 32;
    if (fm.moving) {
        --fm.moving;
        rx.repair = 0;
        return changed;
    }
    /* The spatial nuller demands a stable instantaneous direction. FM
     * repair can tolerate slow changes of steering in reflected channels.
     * Reject a diffuse array or a sudden change of received power. */
    if ((rx.metrics & MOTION) && !(rx.slow.blocks >= 40 && rx.concentration > .52f &&
         rx.snr > .50f*rx.mean && rx.snr < 1.8f*rx.mean && rx.snr < (rx.wide ? 900 : 1500))) return changed;
    fm.flags = TRACK;
    if (rx.snr < (rx.wide ? 1700 : 3000)) fm.flags |= RESTORE;
    /* Smoothly hand the ordinary discriminator back its full bandwidth.
     * CP SNR is measured after the mode-specific front end. */
    float level = rx.snr * (rx.wide ? .020f : .012f);
    fm.mix = (int)(256 * strength * fminf(1, fmaxf(0, (16-level)/5)) + .5f);
    if (fm.mix && level < 12) fm.flags |= WEAK;
    if (fm.mix && level < 5) fm.flags |= DEEP;
    if (RESCUE_OMIT == NO_FM) fm.mix = 0;
    if (fm.mix) {
        fm.tip = (rx.pal ? 40 : 38) + (int)fminf(11,level);
        /* At the FM threshold the recovered video swing shrinks. Match
         * the measured sync height to it instead of crushing contrast. */
        float knee = !rx.wide ? 8 : rx.concentration < .79f ? 7 : 5.5f;
        fm.tip -= (int)fminf(rx.wide ? 3 : 5, fmaxf(0, knee-level));
        rx.repair = 0;
        if (RESCUE_OMIT != NO_ARM_VOTE) arm_evidence(iq, n, stride, dc);
    }
    return changed;
}

/* Match the sync tone inside the piece already acquired by #49. Keep the
 * normal three-sample filter centre. At a boundary only history and the
 * current piece are accessible. Reject a diffuse or missing carrier. */
static void tone_weights(const int16_t *i, const int16_t *q, int n) {
    for (int k = 0; k < n; k += GROUP) {
        int pos = k - (WINDOW-GROUP)/2;
        if (pos + WINDOW > n) pos = n-WINDOW;
        /* Independent partial sums allow SIMD with strict FP semantics. */
        float power[4] = {0}, real[4] = {0}, imag[4] = {0};
        for (int j = 0; j < WINDOW; j += 4) {
            for (int lane = 0; lane < 4; ++lane) {
                int l = j+lane;
                float a = i[pos+l], b = q[pos+l];
                real[lane] += a*fm.cosine[l] - b*fm.sine[l];
                imag[lane] += a*fm.sine[l] + b*fm.cosine[l];
                power[lane] += a*a + b*b;
            }
        }
        float p = 1, r = 0, s = 0;
        for (int lane = 0; lane < 4; ++lane) {
            r += real[lane];
            s += imag[lane];
            p += power[lane];
        }
        float likelihood = (r*r+s*s)/(p*WINDOW) + .10f*fm.arms[k/ARM_GROUP];
        fm.weight[k/GROUP] = (uint8_t)fminf(128, fmaxf(0, 1600*(likelihood-.145f)));
    }
}

static inline int fir7(const int16_t *z, const int c[4]) {
    int sum = c[0]*z[0];
    for (int j = 1; j <= 3; ++j) sum += c[j]*(z[-j]+z[j]);
    return (sum+8192)>>14;
}

int array_filter(iqlp_t *lp, int n, const uint8_t *lut, uint8_t *raw) {
    if (!fm.mix) return 0;
    iqlp_begin(lp);
    const int16_t *i = iqlp_i(lp)-3, *q = iqlp_q(lp)-3;
    tone_weights(i, q, n);
    int c[4] = {12770, 2856, -1378, 329};
    const int weak[4] = {10600, 4440, -1320, -228};
    for (int j=0; j<4; ++j) c[j] += ((weak[j]-c[j])*fm.mix+128)>>8;
    for (int k = 0; k < n; ++k) {
        raw[k] = phase_of(fir7(i+k,c), fir7(q+k,c), lut);
        /* A second, less impulsive frequency estimate on the same centre.
         * Scale down before products to cover even saturated IQ. */
        int x = (i[k-1]+i[k-2])>>2, y = (q[k-1]+q[k-2])>>2;
        int u = (i[k+1]+i[k])>>2, v = (q[k+1]+q[k])>>2;
        fm.lag[k] = (int8_t)phase_of(x*u+y*v, x*v-y*u, lut);
    }
    iqlp_kept(lp,n);
    return 1;
}

int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    int changed = unified_phase(mixed, phase, n, strength);
    if (!fm.mix) {
        if (n > 0) fm.previous = phase[n-1];
        if (fm.rotation)
            for (int j=0; j<n; ++j) phase[j] += fm.rotation;
        return changed;
    }
    /* Modify FM increments after the stock DC estimator. Integrating only
     * the correction preserves continuity when returning to the direct path. */
    int rot = fm.rotation, prev = fm.previous;
    for (int k = 0; k < n; ++k) {
        int d = (int8_t)(phase[k]-prev);
        prev = phase[k];
        int w = fm.weight[k/GROUP];
        int smooth = (fm.lag[k]-2*d)*10;
        int delta = (128-w)*smooth + w*(-fm.tip-d)*64;
        rot += (fm.mix*delta + (1<<20)) >> 21;
        phase[k] += rot;
    }
    fm.previous = prev;
    fm.rotation = rot;
    return 1;
}

void array_sync(fm_cvbs_demod_t *d, int ends, uint8_t flags) {
    if (flags & TRACK) rescue_sync(d, ends);
}
void array_rows_state(field_t *f, const uint8_t lines[][FIELD_W],
                      int first, int end, uint8_t flags, float strength) {
    if (flags & WEAK) rescue_weak(f, lines, first, end, strength, flags & DEEP);
    else if (flags & RESTORE) rescue_detail(f, lines, first, end, strength);
}

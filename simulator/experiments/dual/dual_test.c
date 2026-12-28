// SPDX-License-Identifier: AGPL-3.0-or-later
#include <assert.h>
#include <stdio.h>
#include "dual.c"

static uint32_t state = 0x9910b;
static int rnd(void) {
    state = state * 1664525u + 1013904223u;
    return (int)(state >> 16);
}

/* Rebuild each window independently without the recurrence. Compare
 * with both the quantized reference and an unquantized dot product. */
static void weights(int pal, int n, int mode) {
    tone_table t;
    tone_init(&t, pal);
    int16_t *ri = malloc((n+PRE)*sizeof *ri), *rq = malloc((n+PRE)*sizeof *rq);
    uint8_t *w = malloc((n+3)/4);
    assert(ri && rq && w);
    int16_t *i = ri+PRE, *q = rq+PRE;
    for (int j = -PRE; j < n; ++j) {
        double phase = (pal ? 1.24 : 1.20)*j;
        int scale = 16 << (rnd()%4);
        i[j] = mode == 1 ? (int16_t)lrint(14500*cos(phase)) : (int8_t)rnd()*scale;
        q[j] = mode == 1 ? (int16_t)lrint(-14500*sin(phase)) : (int8_t)rnd()*scale;
        if (mode == 2) i[j] = q[j] = 0;
        if (mode == 3) i[j] = q[j] = (j & 4) ? INT16_MIN : INT16_MAX;
    }
    tone_weights(i,q,n,&t,w);
    for (int k = 0; k < n; k+=GROUP) {
        int pos = k-PRE, offset = k % t.period;
        if (pos+WINDOW > n) {
            pos = n-WINDOW;
            offset = (n+PRE)%GROUP ? 0 : (pos+PRE)%t.period;
        }
        tone_sum z = {0};
        for (int j=0; j<WINDOW; ++j) {
            int x = i[pos+j]>>4, y = q[pos+j]>>4;
            int at = (offset+j)%t.period;
            z.r += (x*t.c[at]-y*t.s[at])>>11;
            z.s += (x*t.s[at]+y*t.c[at])>>11;
            z.power += x*x+y*y;
        }
        int weight = w[k/GROUP];
        assert(weight == confidence(z) && weight <= 128 && weight%8 == 0);
        if (mode == 1) assert(weight == 128);
        if (mode == 2) assert(!weight);
        if (z.power > 100000) {
            double p = ((double)z.r*z.r + (double)z.s*z.s)/(16.0*WINDOW*z.power);
            double ref = fmin(128, fmax(0,1600*(p-.145)));
            assert(fabs(weight-ref) < 7);
        }
    }
    free(ri); free(rq); free(w);
}

static void blend(int n, int mix) {
    uint8_t actual[IQP_SMALL_N+1], expected[IQP_SMALL_N], weights[IQP_SMALL_N/4];
    int8_t lag[IQP_SMALL_N];
    uint8_t previous = rnd(), rotation = rnd();
    int p = previous, a = rotation, tip = 33+rnd()%19;
    for (int j = 0; j < n; ++j) {
        if (!(j&3)) weights[j/4] = rnd()%129;
        int w = weights[j/4];
        lag[j] = rnd();
        actual[j] = rnd();
        int d = (int8_t)(actual[j]-p);
        int delta = (128-w)*(lag[j]-2*d)*10 - w*(tip+d)*64;
        a += (mix*delta + (1<<20))>>21;
        p = actual[j];
        expected[j] = p+a;
    }
    actual[n] = 99;
    dual_blend(actual,lag,weights,n,mix,tip,&previous,&rotation);
    assert(actual[n] == 99 && previous == p && rotation == (uint8_t)a);
    assert(!memcmp(actual,expected,n));
}

static void filter_test(void) {
    int16_t si[IQP_SMALL_N+6], sq[IQP_SMALL_N+6];
    uint8_t lut[IQP_LUT_SIZE], out[IQP_SMALL_N];
    iqp_build_phase_lut(lut);
    for (int mix=0; mix<=256; ++mix) {
        int n = IQP_SMALL_N-mix%64;
        int c[4] = {12770, 2856, -1378, 329};
        const int weak[4] = {10600, 4440, -1320, -228};
        for (int j=0; j<4; ++j) c[j] += ((weak[j]-c[j])*mix+128)>>8;
        for (int j=0; j<n+6; ++j) {
            si[j] = j%7 ? (int8_t)rnd()*128 : -16384;
            sq[j] = j%4 ? (int8_t)rnd()*128 : 16256;
        }
        dual_filter(si+3,sq+3,n,c,lut,out);
        for (int j=0; j<n; ++j)
            assert(out[j]==phase_of(fir7(si+j+3,c),fir7(sq+j+3,c),lut));
    }
}

static void transition(int wide, int n) {
    static iqlp_t lp;
    static uint8_t lut[IQP_LUT_SIZE];
    cp_mrc4_t m = {.snr=180, .W={55,1,48,4,63,1,41,-1}};
    uint8_t phase[IQP_SMALL_N+1];
    array_reset(!wide,wide ? 20 : 10);
    int stride = wide ? 4 : 2;
    for (int j = 0; j < 400; ++j) {
        assert(!array_process(&m,NULL,n,stride,0,0,NULL,1));
        if (j < 312) assert(!array_flags());
    }
    assert(fm.gate.mix == 256 && (array_flags() & WEAK));
    iqlp_reset(&lp);
    iqp_build_phase_lut(lut);
    for (int k=0; k<n; ++k) {
        iqlp_i(&lp)[k] = (k&1) ? 16256 : -16384;
        iqlp_q(&lp)[k] = (k&2) ? 16256 : -16384;
    }
    phase[n] = 173;
    assert(array_filter(&lp,n,lut,phase));
    assert(array_phase(NULL,phase,n,1) && phase[n] == 173);
    int last = phase[n-1];
    m.W[0] = -55; m.W[4] = -63;
    assert(!array_process(&m,NULL,n,stride,0,0,NULL,1));
    assert(!fm.gate.mix && !(array_flags() & TRACK));
    phase[0] = fm.previous+7;
    phase[1] = fm.previous-3;
    assert(!array_filter(&lp,n,lut,phase));
    assert(!array_phase(NULL,phase,2,1));
    assert((int8_t)(phase[0]-last)==7 && (int8_t)(phase[1]-phase[0])==-10);
    array_reset(!wide,wide ? 20 : 10);
    assert(!array_metrics() && !array_flags() && !fm.rotation && !fm.gate.release);
}

int main(void) {
    filter_test();
    int lengths[] = {128,129,130,131,224,768,1919,1920,2015,2016};
    for (unsigned j=0; j<sizeof lengths/sizeof lengths[0]; ++j) {
        int n = lengths[j];
        for (int pal=0; pal<2; ++pal) {
            for (int m=0; m<4; ++m) weights(pal,n,m);
            transition(pal,n);
        }
        for (int mix=1; mix<=256; ++mix) blend(n,mix);
    }
    for (int n=0; n<128; ++n) blend(n,256);
    puts("Sliding tone, fusion, motion veto and continuity passed.");
    return 0;
}

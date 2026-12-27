// SPDX-License-Identifier: AGPL-3.0-or-later
/* Two complementary branches (1 +/- z^-2)/2 collapse to a direct sum
 * and a two-sample-old sum. Use one fused rounding, with five extra
 * fractional bits versus the CP. There is no delayed output queue. */
#pragma once
#include <string.h>
#if defined(__SSE2__) && !defined(UNIFIED_SCALAR)
#include <emmintrin.h>
#define UNIFIED_SSE2
#endif

enum { DELAY = 2, UNIT = 32 };
typedef struct {
    int16_t i[8], q[8];
    int bi, bq;
} packed_tap;

static packed_tap pack_tap(const cf w[4], float scale, int dc) {
    packed_tap h = {0};
    for (int a = 0; a < 4; ++a) {
        int i = (int)lrintf(crealf(w[a])*scale);
        int q = (int)lrintf(-cimagf(w[a])*scale);
        h.i[2*a] = h.q[2*a+1] = i;
        h.i[2*a+1] = -q;
        h.q[2*a] = q;
        h.bi += (i-q)*dc;
        h.bq += (i+q)*dc;
    }
    return h;
}

#ifdef UNIFIED_SSE2
static inline __m128i expand(const uint32_t *p, int stride) {
    __m128i a = _mm_loadl_epi64((const __m128i_u *)p);
    a = _mm_unpacklo_epi8(a, _mm_cmpgt_epi8(_mm_setzero_si128(), a));
    if (stride == 2) return a;
    __m128i b = _mm_loadl_epi64((const __m128i_u *)(p+2));
    b = _mm_unpacklo_epi8(b, _mm_cmpgt_epi8(_mm_setzero_si128(), b));
    return _mm_srai_epi16(_mm_add_epi16(a,b),1);
}
static inline __m128i products(__m128i x, __m128i lag, __m128i a, __m128i b) {
    return _mm_add_epi32(_mm_madd_epi16(x,a), _mm_madd_epi16(lag,b));
}
static inline __m128i filtered(__m128i x, __m128i lag, __m128i ai, __m128i aq, __m128i bi, __m128i bq) {
    __m128i i = products(x,lag,ai,bi), q = products(x,lag,aq,bq);
    __m128i t = _mm_add_epi32(_mm_unpacklo_epi32(i,q),_mm_unpackhi_epi32(i,q));
    return _mm_add_epi32(t,_mm_srli_si128(t,8));
}
#endif

static int clip8(int z) { return z < -128 ? -128 : z > 127 ? 127 : z; }

static void emit(const packed_tap *a, const packed_tap *b, const uint32_t *iq,
                 const uint32_t *past, int n, int stride, int up, uint8_t *dst) {
    int shift = 13-up, ri = (a->bi+b->bi)/4 + (1 << (shift-1));
    int rq = (a->bq+b->bq)/4 + (1 << (shift-1)), k = 0;
#ifdef UNIFIED_SSE2
    __m128i ai = _mm_loadu_si128((const __m128i_u *)a->i), aq = _mm_loadu_si128((const __m128i_u *)a->q);
    __m128i bi = _mm_loadu_si128((const __m128i_u *)b->i), bq = _mm_loadu_si128((const __m128i_u *)b->q);
    __m128i bias = _mm_setr_epi32(ri,rq,ri,rq);
    __m128i lo = expand(past,stride), hi = expand(past+stride,stride);
    for (; k+1 < n; k+=2) {
        __m128i x = expand(iq+k*stride,stride), y = expand(iq+(k+1)*stride,stride);
        __m128i first = filtered(x,lo,ai,aq,bi,bq), second = filtered(y,hi,ai,aq,bi,bq);
        lo = x; hi = y;
        __m128i z = _mm_add_epi32(bias,_mm_unpacklo_epi64(first,second));
        z = _mm_sra_epi32(z,_mm_cvtsi32_si128(shift));
        z = _mm_packs_epi32(z,z);
        uint32_t bytes = _mm_cvtsi128_si32(_mm_packs_epi16(z,z));
        memcpy(dst+2*k,&bytes,sizeof bytes);
    }
#endif
    for (; k<n; ++k) {
        const uint32_t *x = iq+k*stride, *y = k < DELAY ? past+k*stride : x-DELAY*stride;
        int i = ri, q = rq;
        for (int j = 0; j < 2; ++j) {
            uint32_t u = stride == 4 ? cp_shadd8(x[j],x[j+2]) : x[j];
            uint32_t v = stride == 4 ? cp_shadd8(y[j],y[j+2]) : y[j];
            for (int l = j*4; l < j*4+4; ++l, u >>= 8, v >>= 8) {
                i += a->i[l]*(int8_t)u + b->i[l]*(int8_t)v;
                q += a->q[l]*(int8_t)u + b->q[l]*(int8_t)v;
            }
        }
        dst[2*k] = (uint8_t)clip8(i >> shift);
        dst[2*k+1] = (uint8_t)clip8(q >> shift);
    }
}

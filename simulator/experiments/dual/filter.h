// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "../../../mod/view/phase16.h"

static inline int fir7(const int16_t *z, const int c[4]) {
    int sum = c[0]*z[0];
    for (int j = 1; j <= 3; ++j) sum += c[j]*(z[-j]+z[j]);
    return (sum+8192)>>14;
}

#if defined(__SSE2__) && !defined(DUAL_SCALAR)
#include <emmintrin.h>

/* The lab supplies scaled IQ8 in [-16384,16256]. Even the sum of
 * two negative rails fits in an int16. Accumulate into signed words. */
static inline __m128i pairs8(const int16_t *z, int j) {
    return _mm_add_epi16(_mm_loadu_si128((const __m128i_u *)(z-j)),
                         _mm_loadu_si128((const __m128i_u *)(z+j)));
}
static inline __m128i fir8(const int16_t *z, __m128i a, __m128i b) {
    __m128i m = _mm_loadu_si128((const __m128i_u *)z), p = pairs8(z,1);
    __m128i q = pairs8(z,2), r = pairs8(z,3), bias = _mm_set1_epi32(8192);
    __m128i lo = _mm_add_epi32(_mm_madd_epi16(_mm_unpacklo_epi16(m,p),a),
                               _mm_madd_epi16(_mm_unpacklo_epi16(q,r),b));
    __m128i hi = _mm_add_epi32(_mm_madd_epi16(_mm_unpackhi_epi16(m,p),a),
                               _mm_madd_epi16(_mm_unpackhi_epi16(q,r),b));
    return _mm_packs_epi32(_mm_srai_epi32(_mm_add_epi32(lo,bias),14),
                           _mm_srai_epi32(_mm_add_epi32(hi,bias),14));
}
#endif

static inline void dual_filter(const int16_t *i, const int16_t *q, int n, const int c[4],
                               const uint8_t *lut, uint8_t *out) {
    int k = 0;
#if defined(__SSE2__) && !defined(DUAL_SCALAR)
    __m128i a = _mm_setr_epi16(c[0],c[1],c[0],c[1],c[0],c[1],c[0],c[1]);
    __m128i b = _mm_setr_epi16(c[2],c[3],c[2],c[3],c[2],c[3],c[2],c[3]);
    for (; k+32<=n; k+=32) {
        int16_t re[32], im[32];
        for (int j=0; j<32; j+=8) {
            _mm_storeu_si128((__m128i_u *)(re+j),fir8(i+k+j,a,b));
            _mm_storeu_si128((__m128i_u *)(im+j),fir8(q+k+j,a,b));
        }
        for (int j=0; j<32; ++j)
            out[k+j] = phase_of(re[j],im[j],lut);
    }
#endif
    for (; k<n; ++k) out[k] = phase_of(fir7(i+k,c),fir7(q+k,c),lut);
}

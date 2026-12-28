// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <stdint.h>

/* At full strength factor the rounded corrected increment. This needs
 * one variable product. Neither path depends on a preceding repair. */
static inline int dual_increment(int d, int lag, int w, int tip, int mix) {
    if (mix == 256)
        return (((5*lag + 22*d + 32*tip)*(128-w) + 2048) >> 12) - tip;
    int delta = (128-w)*(lag-2*d)*10 - w*(tip+d)*64;
    return d + ((mix*delta + (1<<20)) >> 21);
}

#if defined(__SSE2__) && !defined(DUAL_SCALAR)
#include <emmintrin.h>
static inline __m128i blend8(__m128i d, __m128i lag, __m128i w, int tip) {
    __m128i a = _mm_mullo_epi16(lag,_mm_set1_epi16(5));
    __m128i b = _mm_mullo_epi16(d,_mm_set1_epi16(22));
    __m128i x = _mm_add_epi16(_mm_add_epi16(a,b),_mm_set1_epi16(32*tip));
    __m128i f = _mm_slli_epi16(_mm_sub_epi16(_mm_set1_epi16(128),w),5);
    /* High half gives floor(product / 2048). Keep the last rounding bit. */
    __m128i y = _mm_mulhi_epi16(x,f);
    return _mm_srai_epi16(_mm_add_epi16(y,_mm_set1_epi16(1-2*tip)),1);
}
#endif

/* In the lab the downstream decoder consumes angles. For FM transport the
 * corrected increment can be emitted directly, without the prefix sum. */
static inline void dual_blend(uint8_t *phase, const int8_t *lag, const uint8_t *weights,
                              int n, int mix, int tip, uint8_t *previous, uint8_t *rotation) {
    int k = 0;
    uint8_t prev = *previous, repaired = prev + *rotation;
#if defined(__SSE2__) && !defined(DUAL_SCALAR)
    if (mix == 256) {
        const __m128i zero = _mm_setzero_si128();
        for (; k+16 <= n; k+=16) {
            __m128i raw = _mm_loadu_si128((const __m128i_u *)(phase+k));
            __m128i before = _mm_or_si128(_mm_slli_si128(raw,1),_mm_cvtsi32_si128(prev));
            __m128i d = _mm_sub_epi8(raw,before);
            __m128i l = _mm_loadu_si128((const __m128i_u *)(lag+k));
            __m128i ds = _mm_cmpgt_epi8(zero,d), ls = _mm_cmpgt_epi8(zero,l);
            __m128i w = _mm_loadu_si32(weights+k/GROUP);
            w = _mm_unpacklo_epi8(w,zero);
            w = _mm_unpacklo_epi16(w,w);
            __m128i lo = blend8(_mm_unpacklo_epi8(d,ds), _mm_unpacklo_epi8(l,ls),
                                _mm_unpacklo_epi32(w,w),tip);
            __m128i hi = blend8(_mm_unpackhi_epi8(d,ds), _mm_unpackhi_epi8(l,ls),
                                _mm_unpackhi_epi32(w,w),tip);
            __m128i out = _mm_packs_epi16(lo,hi);
            out = _mm_add_epi8(out,_mm_slli_si128(out,1));
            out = _mm_add_epi8(out,_mm_slli_si128(out,2));
            out = _mm_add_epi8(out,_mm_slli_si128(out,4));
            out = _mm_add_epi8(out,_mm_slli_si128(out,8));
            out = _mm_add_epi8(out,_mm_set1_epi8((char)repaired));
            prev = (uint8_t)(_mm_extract_epi16(raw,7)>>8);
            repaired = (uint8_t)(_mm_extract_epi16(out,7)>>8);
            _mm_storeu_si128((__m128i_u *)(phase+k),out);
        }
    }
#endif
    for (; k < n; ++k) {
        int d = (int8_t)(phase[k]-prev);
        prev = phase[k];
        repaired += dual_increment(d,lag[k],weights[k/GROUP],tip,mix);
        phase[k] = repaired;
    }
    *previous = prev;
    *rotation = repaired - prev;
}

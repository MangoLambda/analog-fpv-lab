// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include "lag.h"

#if defined(__SSE2__) && !defined(DUAL_SCALAR)
#include <emmintrin.h>

#define LAG_LANES 8
#define LAG_FN(name) dual_##name##8
#define LAG_OP(name) _mm_##name
#define LAG_REG(name) _mm_##name##_si128
#define LAG_V __m128i
#define LAG_ATTR
#include "lag_x86.h"

#if !defined(DUAL_NO_AVX2) && (defined(__GNUC__) || defined(__clang__)) && (defined(__i386__) || defined(__x86_64__))
#include <immintrin.h>
#define DUAL_HAVE_AVX2
#define LAG_ATTR __attribute__((target("avx2")))

#define LAG_LANES 16
#define LAG_FN(name) dual_##name##16
#define LAG_OP(name) _mm256_##name
#define LAG_REG(name) _mm256_##name##_si256
#define LAG_V __m256i
#include "lag_x86.h"
#endif
#endif

/* Raw indices -5 through -2 can straddle a gain change at the
 * beginning of a piece. Preserve the full scaled history there. All
 * later pairs share the same gain, so the dot and cross have a known
 * bound and a fixed shift suffices. No lane-specific normalization. */
static inline void dual_lag_batch(const int16_t *i, const int16_t *q, int n, int up, int8_t *out) {
    int k = 0;
    for (; k<n && k<5; ++k) {
        int x = (i[k-1]+i[k-2])>>2, y = (q[k-1]+q[k-2])>>2;
        int u = (i[k+1]+i[k])>>2, v = (q[k+1]+q[k])>>2;
        out[k] = (int8_t)dual_lag_phase(x*u+y*v,x*v-y*u);
    }
    const int shift = 7-up;
#if defined(__SSE2__) && !defined(DUAL_SCALAR)
#ifdef DUAL_HAVE_AVX2
    if (n-k>=16 && __builtin_cpu_supports("avx2"))
        k += dual_vec16(i+k,q+k,n-k,shift,out+k);
#endif
    if (n-k>=8) k += dual_vec8(i+k,q+k,n-k,shift,out+k);
#endif
    for (; k<n; ++k) {
        int x = (i[k-1]+i[k-2])>>shift, y = (q[k-1]+q[k-2])>>shift;
        int u = (i[k+1]+i[k])>>shift, v = (q[k+1]+q[k])>>shift;
        out[k] = (int8_t)dual_lag_turn((x*u+y*v)>>4,(x*v-y*u)>>4);
    }
}

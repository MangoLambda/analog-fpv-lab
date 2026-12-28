// SPDX-License-Identifier: AGPL-3.0-or-later
/* Included once per x86 vector width by lag_simd.h. LAG_OP selects the
 * matching intrinsic. AVX2 packs independently within each 128-bit half. */
/* Two scaled IQ8 components sum into a signed halfword. */
LAG_ATTR static inline LAG_V LAG_FN(pair)(const int16_t *p, int shift) {
    LAG_V a = LAG_REG(loadu)((const void *)p);
    LAG_V b = LAG_REG(loadu)((const void *)(p+1));
    return LAG_OP(sra_epi16)(LAG_OP(add_epi16)(a,b),_mm_cvtsi32_si128(shift));
}

LAG_ATTR static inline LAG_V LAG_FN(turn)(LAG_V i, LAG_V q) {
    LAG_V si = LAG_OP(srai_epi16)(i,15), sq = LAG_OP(srai_epi16)(q,15);
    LAG_V a = LAG_REG(xor)(i,si), b = LAG_REG(xor)(q,sq);
    LAG_V x = LAG_OP(add_epi16)(a,b), y = LAG_OP(sub_epi16)(b,a);
    static const int16_t step[6] = {4836,2555,1297,651,326,163};
    LAG_V angle = LAG_OP(set1_epi16)(8192+4836+2555+1297+651+326+163);
    for (int k=1; k<=6; k++) {
        LAG_V neg = LAG_OP(srai_epi16)(y,15);
        LAG_V dx = LAG_REG(xor)(LAG_OP(srai_epi16)(y,k),neg);
        LAG_V dy = LAG_REG(xor)(LAG_OP(srai_epi16)(x,k),neg);
        x = LAG_OP(add_epi16)(LAG_OP(sub_epi16)(x,neg),dx);
        y = LAG_OP(sub_epi16)(LAG_OP(add_epi16)(y,neg),dy);
        angle = LAG_OP(sub_epi16)(angle,LAG_REG(and)(neg,LAG_OP(set1_epi16)(2*step[k-1])));
    }
    LAG_V flip = LAG_REG(xor)(si,sq);
    angle = LAG_OP(sub_epi16)(LAG_REG(xor)(angle,flip),flip);
    angle = LAG_OP(add_epi16)(angle,LAG_OP(slli_epi16)(si,15));
    return LAG_OP(srai_epi16)(LAG_OP(add_epi16)(angle,LAG_OP(set1_epi16)(128)),8);
}

LAG_ATTR static int LAG_FN(vec)(const int16_t *i, const int16_t *q, int n, int shift, int8_t *out) {
    int k = 0;
    for (; k+LAG_LANES<=n; k+=LAG_LANES) {
        LAG_V x = LAG_FN(pair)(i+k-2,shift), y = LAG_FN(pair)(q+k-2,shift);
        LAG_V u = LAG_FN(pair)(i+k,shift), v = LAG_FN(pair)(q+k,shift);
        LAG_V nu = LAG_OP(sub_epi16)(LAG_REG(setzero)(),u);
        LAG_V lo = LAG_OP(unpacklo_epi16)(x,y), hi = LAG_OP(unpackhi_epi16)(x,y);
        LAG_V a = LAG_OP(madd_epi16)(lo,LAG_OP(unpacklo_epi16)(u,v));
        LAG_V b = LAG_OP(madd_epi16)(lo,LAG_OP(unpacklo_epi16)(v,nu));
        LAG_V c = LAG_OP(madd_epi16)(hi,LAG_OP(unpackhi_epi16)(u,v));
        LAG_V d = LAG_OP(madd_epi16)(hi,LAG_OP(unpackhi_epi16)(v,nu));
        a = LAG_OP(srai_epi32)(a,4);
        b = LAG_OP(srai_epi32)(b,4);
        c = LAG_OP(srai_epi32)(c,4);
        d = LAG_OP(srai_epi32)(d,4);
        LAG_V ph = LAG_FN(turn)(LAG_OP(packs_epi32)(a,c),LAG_OP(packs_epi32)(b,d));
#if LAG_LANES == 16
        __m128i bytes = _mm_packs_epi16(_mm256_castsi256_si128(ph),_mm256_extracti128_si256(ph,1));
        _mm_storeu_si128((__m128i_u *)(out+k),bytes);
#else
        _mm_storel_epi64((__m128i_u *)(out+k),_mm_packs_epi16(ph,ph));
#endif
    }
    return k;
}

#undef LAG_FN
#undef LAG_OP
#undef LAG_REG
#undef LAG_ATTR
#undef LAG_LANES
#undef LAG_V

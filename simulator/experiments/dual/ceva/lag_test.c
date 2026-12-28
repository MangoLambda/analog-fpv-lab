// SPDX-License-Identifier: AGPL-3.0-or-later
#include "lag_simd.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

static int16_t sample(int mode, int j) {
    static uint32_t state = 1;
    state = state * 1664525u + 1013904223u;
    const int16_t rails[] = {-128, 127, -1, 0, 1, -64, 63, 7};
    switch (mode) {
    case 0: return (int16_t)(state >> 16);
    case 1: return rails[state >> 29];
    case 2: return (int16_t)((int)(state >> 27)-16);
    case 3: return rails[j % 8];
    default: return rails[mode-4];
    }
}

static void check(int n, int mode) {
    int16_t *r = malloc((n+3) * sizeof *r), *s = malloc((n+3) * sizeof *s);
    int8_t *out = malloc((size_t)n+1);
    assert(r && s && out);
    int up = (mode+n)%4;
    for (int j=0; j<n+3; ++j) {
        int gain = 128 >> (j<5 ? 3-up : up);
        r[j] = (int8_t)sample(mode,j)*gain;
        s[j] = (int8_t)sample(mode,j+3)*gain;
    }
    out[0] = 42;
    dual_lag_batch(r+2,s+2,n,up,out+1);
    assert(out[0] == 42);
    for (int j=0; j<n; ++j) {
        int x = (r[j]+r[j+1])>>2, y = (s[j]+s[j+1])>>2;
        int u = (r[j+2]+r[j+3])>>2, v = (s[j+2]+s[j+3])>>2;
        int shift = 2*(5-up) + 4;
        int a = x*u+y*v, b = x*v-y*u;
        uint8_t expected = j < 5 ? dual_lag_phase(a,b) : dual_lag_turn(a>>shift,b>>shift);
        assert(out[1+j] == (int8_t)expected);
    }
    free(out);
    free(s);
    free(r);
}

int main(void) {
    for (int mode=0; mode<12; ++mode) {
        for (int n=0; n<=129; ++n) check(n,mode);
        for (int n=1904; n<=2016; ++n) check(n,mode);
    }
    puts("Lag batches match scalar CORDIC.");
    return 0;
}

// SPDX-License-Identifier: AGPL-3.0-or-later
/* Verify causality and phase continuity independently of the video decoder. */
#include <assert.h>
#include <string.h>
#include "guard.h"

enum { N = 2016 };
static uint8_t iq[2*N], phase[N], first[N];

static void make(int impulses) {
    for (int k = 0; k < N; ++k) {
        int noisy = impulses && k % 200 < 9;
        iq[2*k] = noisy ? 110 : 30;
        phase[k] = (uint8_t)(13*k + (noisy && !(k & 1) ? 95 : 0));
    }
}

int main(void) {
    fm_guard_reset();
    make(1);
    fm_guard_process(iq, phase, N, 1);
    fm_guard_state start = fm_guard;
    make(1);
    assert(fm_guard_process(iq, phase, N, 1));
    memcpy(first, phase, N);
    fm_guard_state repaired = fm_guard;
    fm_guard = start;
    make(1);
    memset(phase + 1204, 0, N-1204);
    memset(iq + 2*1204, 0, 2*(N-1204));
    fm_guard_process(iq, phase, N, 1);
    assert(!memcmp(phase, first, 1204));

    /* A previous repair may leave an arbitrary common rotation. */
    fm_guard = repaired;
    fm_guard.rotation = 87;
    fm_guard.last = (uint8_t)-13;
    make(0);
    fm_guard_process(iq, phase, N, 1);
    for (int k = 0; k < N; ++k) assert(phase[k] == (uint8_t)(87 + 13*k));
    fm_guard_reset();
    make(0);
    assert(!fm_guard_process(iq, phase, N, 1));
    for (int k = 0; k < N; ++k) assert(phase[k] == (uint8_t)(13*k));
    return 0;
}

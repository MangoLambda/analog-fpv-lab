// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "restore.h"
#include <assert.h>

static field_t f;
static uint8_t phase[1024];

int main(void) {
    memset(f.y, 96, sizeof f.y);
    memset(f.c, 128, sizeof f.c);
    memset(f.tip, 32, sizeof f.tip);
    f.h = 240;
    for (int y = 0; y < 5; ++y) {
        f.y[y][80] = 112;
        f.c[0][y][40] = 144;
    }
    f.y[1][120] = f.y[1][160] = 230;
    f.y[0][160] = 230;
    f.click[1][120/8] = f.click[1][160/8] = 1;
    f.tip[2] = 0;
    f.noise[3] = LOST_NOISE;
    restore_rows(&f, 1, 4, phase, sizeof phase, 1);
    assert(f.y[1][80] == 112 && f.c[0][1][40] == 144);
    for (unsigned k = 0; k < sizeof phase; ++k) phase[k] = (k & 1) ? 50 : 0;
    restore_rows(&f, 1, 4, phase, sizeof phase, 1);
    assert(f.y[1][80] == 104);
    assert(f.y[1][120] == 163);
    assert(f.y[1][160] == 230); /* The line above supports this thin stroke. */
    for (int y = 0; y < 5; ++y) {
        if (y != 1) assert(f.y[y][80] == 112);
        assert(f.c[0][y][40] == 144); /* Sustained heavy noise bypasses colour. */
    }
    return 0;
}

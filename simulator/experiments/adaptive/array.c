// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "../covmrc/spatial.h"

static stability track;
static int enabled;

void array_reset(int pal, int bandwidth_mhz) {
    track = (stability){0};
    /* Receiver settings only. A rare PAL sync shift and narrowband
     * lock losses outweigh the gain in those modes. */
    enabled = !pal && bandwidth_mhz == 20;
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    return enabled && stable(&track, base) &&
           spatial_combine(&track, base, iq, n, stride, dc, up, mixed, strength, 1);
}

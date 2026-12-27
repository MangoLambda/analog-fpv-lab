// SPDX-License-Identifier: AGPL-3.0-or-later
#include "experiment.h"
#include "../covmrc/spatial.h"
#include "../fmguard/guard.h"

static stability steering, long_term;
static unsigned cadence;
static int coherent;
static int wide, ntsc, repair;
static float snr, power;

void array_reset(int pal, int bandwidth_mhz) {
    steering = long_term = (stability){0};
    cadence = coherent = 0;
    wide = bandwidth_mhz == 20;
    ntsc = !pal;
    power = snr = 0;
    repair = 0;
    fm_guard_reset();
}

int array_process(const cp_mrc4_t *base, const uint32_t *iq, int n, int stride, int dc,
                  int up, uint8_t *mixed, float strength) {
    repair = 0;
    if (!ntsc) return 0;
    if (!cadence) power = snr = base->snr;
    snr += (base->snr - snr) * (1.f / 32);
    power += (snr - power) * (1.f / 256);
    /* Brief coherence in a moving reflection can fool the short tracker.
     * Sample the same projector at one eighth the rate. Require a tight
     * cluster and agreement between the short and long signal estimates.
     * The receiver emits #49 throughout qualification and on every veto. */
    if (!(cadence++ & 7)) {
        coherent = stable(&long_term, base);
        float concentration = 0;
        for (int i = 0; i < 4; ++i)
            for (int j = 0; j <= i; ++j)
                concentration += (i == j ? 1 : 2) * norm2(long_term.history.a[i][j]);
        coherent &= concentration > .96f;
    }
    if (!stable(&steering, base) || !coherent || snr < 700 ||
        snr < .72f * power || snr > 1.4f * power) return 0;
    if (wide && spatial_combine(&steering, base, iq, n, stride, dc, up, mixed, strength, 1))
        return 1;
    repair = snr > 1536;
    return 0;
}

int array_phase(const uint8_t *mixed, uint8_t *phase, int n, float strength) {
    if (repair) return fm_guard_process(mixed,phase,n,strength);
    /* A past increment repair must not create a phase discontinuity on
     * bypass. Hold only the constant rotation and forget the detector. */
    uint8_t angle = fm_guard.rotation;
    fm_guard_reset();
    fm_guard.rotation = angle;
    if (angle)
        for (int k = 0; k < n; ++k) phase[k] += angle;
    return 0;
}

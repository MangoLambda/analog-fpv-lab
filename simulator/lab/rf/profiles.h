// SPDX-License-Identifier: AGPL-3.0-or-later
/* Synthetic propagation only. Include after motion() in rf.c. No profile
 * state, channel coefficients or event markers go to either receiver. */
#ifndef SIM_LAB_RF_PROFILES_H
#define SIM_LAB_RF_PROFILES_H

enum profile_kind {
    PROFILE_STANDARD, PROFILE_UNEQUAL, PROFILE_FAST, PROFILE_FAST600,
    PROFILE_SPATIAL, PROFILE_SPATIAL_FAST, PROFILE_ECHOES, PROFILE_COLLINEAR,
    PROFILE_OPEN, PROFILE_FOREST, PROFILE_URBAN, PROFILE_RACE
};

enum { PROFILE_TONES = 16 };
static struct {
    enum profile_kind kind;
    complex_t nominal[4], jammer[4];
    uint64_t phase[4][PROFILE_TONES], step[4][PROFILE_TONES];
} profile_state;

static inline complex_t profile_scale(complex_t z, float k) {
    return (complex_t){z.i * k, z.q * k};
}

#include "flight.h"

static int profile_reset(const char *name, unsigned seed) {
    static const char *const names[] = {
        "standard", "unequal", "fast", "fast600", "spatial", "spatial-fast", "echoes", "collinear",
        "flight-open", "flight-forest", "flight-urban", "flight-race"
    };
    memset(&profile_state, 0, sizeof profile_state);
    if (!name) name = "standard";
    unsigned kind = 0;
    while (kind < sizeof names / sizeof *names && strcmp(name, names[kind])) ++kind;
    if (kind == sizeof names / sizeof *names) return -1;
    profile_state.kind = (enum profile_kind)kind;
    if (kind >= PROFILE_OPEN) {
        flight_reset(seed ? seed : 1337u);
        return 0;
    }
    if (kind == PROFILE_STANDARD || kind == PROFILE_UNEQUAL || kind == PROFILE_ECHOES) return 0;

    /* The profile has its own random stream. Changing propagation cannot
     * shift a noise sample, a packet boundary, or an impulse in rf.c. */
    uint32_t key = seed ? seed : 1337u;
    uint32_t r = key ^ 0x8a36e721u;
    if (!r) r = 1;
    /* A separate permutation of the seed gives one uniformly spaced
     * phase increment over the full circle. No conditioning on the wanted
     * channel, even for nearly indistinguishable directions. */
    uint32_t u = (key + 0x9e3779b9u) * 0x85ebca6bu;
    u = (u ^ (u >> 16)) * 0xc2b2ae35u;
    unsigned progression = u >> 20;
    ray_t base[4];
    motion(base, 1, 0, 0, 0);
    const double hz = kind == PROFILE_FAST600 ? 600.0 : 150.0;
    for (int a = 0; a < 4; ++a) {
        profile_state.nominal[a] = base[a].direct;
        /* rf.c divides the event by 80, giving unit total power. */
        profile_state.jammer[a] = phasor(progression * a, 40);
        for (int k = 0; k < PROFILE_TONES; ++k) {
            /* Stratify arrival angles, jitter independently per antenna.
             * One unsigned wrap is one turn, including negative Doppler. */
            double angle = M_PI * (k + rnd(&r) * 0x1p-32) / PROFILE_TONES;
            profile_state.step[a][k] = (uint64_t)llround(0x1p64 * hz * cos(angle) / RATE);
            profile_state.phase[a][k] = (uint64_t)rnd(&r) << 32;
        }
    }
    return 0;
}

static void profile_motion(ray_t ray[4], float level, float echo, float fade) {
    switch (profile_state.kind) {
    case PROFILE_FAST:
    case PROFILE_FAST600:
    case PROFILE_SPATIAL_FAST: {
        if (fade <= 0) break;
        /* Replace the slow direct-path dip. Keep ensemble power constant
         * while shifting from line of sight to diffuse complex fading. */
        float f = clamp(fade, 0, 1);
        float los = sqrtf(1 - f * f), scatter = f / sqrtf(PROFILE_TONES);
        _Static_assert(LUT == 4096, "phase uses the high twelve bits");
        for (int a = 0; a < 4; ++a) {
            complex_t h = {los, 0};
            for (int k = 0; k < PROFILE_TONES; ++k) {
                uint64_t p = profile_state.phase[a][k] + link.time * profile_state.step[a][k];
                h = add(h, phasor((unsigned)(p >> 52), scatter));
            }
            ray[a].direct = profile_scale(rotate(profile_state.nominal[a], h), level);
        }
        break;
    }
    case PROFILE_ECHOES: {
        if (echo <= 0) break;
        /* Delays are in 15.36 MS/s samples. Both interpolation taps must
         * survive in the same ring at 30.72 MS/s. */
        static const float delay[] = {1.375f, 4.125f, 8.375f, 13.875f};
        static const float strength[] = {0.35f, 0.80f, 0.65f, 1.00f};
        _Static_assert(TAP > 28, "longest echo needs 28 raw samples");
        for (int a = 0; a < 4; ++a) {
            float d = delay[a] * link.os;
            ray[a].lag = (int)d;
            ray[a].fraction = d - ray[a].lag;
            ray[a].reflected = profile_scale(ray[a].reflected, strength[a]);
        }
        break;
    }
    case PROFILE_COLLINEAR: {
        /* A spatial null in this direction also cancels the wanted direct
         * path. Match the total event power used by PROFILE_SPATIAL. */
        float power = 0;
        for (int a = 0; a < 4; ++a) {
            complex_t v = ray[a].direct;
            power += v.i * v.i + v.q * v.q;
        }
        float scale = power > 0 ? 80 / sqrtf(power) : 0;
        for (int a = 0; a < 4; ++a)
            profile_state.jammer[a] = profile_scale(ray[a].direct, scale);
        break;
    }
    default:
        break;
    }
}

static inline complex_t profile_interferer(complex_t event, int a, complex_t ideal_direct) {
    enum profile_kind kind = profile_state.kind;
    if (kind == PROFILE_SPATIAL || kind == PROFILE_SPATIAL_FAST || kind == PROFILE_COLLINEAR)
        return rotate(event, profile_state.jammer[a]);
    return rotate(event, ideal_direct);
}

static inline float profile_noise(int a) {
    /* Voltage multipliers. Mean noise power across antennas stays unity. */
    static const float sigma[] = {1.54919334f, 0.44721360f, 1.0f, 0.63245553f};
    return profile_state.kind == PROFILE_UNEQUAL ? sigma[a] : 1.0f;
}

#endif

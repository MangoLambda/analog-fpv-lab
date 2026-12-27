// SPDX-License-Identifier: AGPL-3.0-or-later
/* Built by antenna_test.py. Keep access to private propagation state here
 * so an experiment never needs the channel coefficients or the reference. */
#include <assert.h>
#include "rf.c"
#include "../replay/replay.h"

static uint8_t picture[240 * 640 * 4], phase[RF_CAPACITY], reference[RF_CAPACITY];

static double power(complex_t z) {
    return z.i * z.i + z.q * z.q;
}

static void check_fading(const char *name, int hz) {
    /* Observe five simulated seconds at 24 kHz. For uniform arrival
     * angles, E[cos²(theta)] = 1/2. Estimate maximum Doppler from the
     * mean squared complex first difference at this high sample rate. */
    enum { rate = 24000, count = 5 * rate };
    double sum[4] = {0}, diff = 0, re[4][4] = {{0}}, im[4][4] = {{0}};
    complex_t prev[4];
    assert(!profile_reset(name, 1337));
    for (int t = 0; t < count; ++t) {
        link.time = (uint64_t)t * (RATE / rate);
        ray_t ray[4];
        motion(ray, 1, 0, 1, 0);
        profile_motion(ray, 1, 0, 1);
        for (int a = 0; a < 4; ++a) {
            complex_t z = ray[a].direct;
            sum[a] += power(z);
            if (t) diff += power((complex_t){z.i - prev[a].i, z.q - prev[a].q});
            prev[a] = z;
            for (int b = 0; b < a; ++b) {
                complex_t v = ray[b].direct;
                re[a][b] += z.i*v.i + z.q*v.q;
                im[a][b] += z.q*v.i - z.i*v.q;
            }
        }
    }
    double total = 0;
    for (int a = 0; a < 4; ++a) {
        total += sum[a];
        for (int b = 0; b < a; ++b)
            assert(hypot(re[a][b], im[a][b]) < 0.12 * sqrt(sum[a] * sum[b]));
    }
    assert(fabs(total/count - 1) < 0.08);
    double estimate = sqrt(2 * diff / total) * rate / (2 * M_PI);
    assert(fabs(estimate - hz) < 0.05 * hz);
}

static void check_profiles(void) {
    rf_reset(0, 1337, 10);
    assert(!profile_reset(NULL, 1337) && profile_reset("typo", 1337) < 0);
    uint32_t noise = link.noise, impulses = link.impulses, data = link.data;
    check_fading("fast", 150);
    check_fading("fast600", 600);
    check_fading("spatial-fast", 150);

    unsigned bins[8] = {0};
    for (unsigned seed = 1; seed <= 4096; ++seed) {
        assert(!profile_reset("spatial", seed));
        complex_t jammer[4];
        for (int a = 0; a < 4; ++a) {
            jammer[a] = profile_interferer((complex_t){1, 0}, a, (complex_t){0, 0});
            assert(fabs(power(jammer[a]) - 1600) < .01);
            if (a > 1) {
                complex_t z = profile_scale(rotate(jammer[a-1], jammer[1]), 1.f/40);
                assert(hypot(z.i-jammer[a].i, z.q-jammer[a].q) < .001);
            }
        }
        double angle = atan2(jammer[1].q, jammer[1].i);
        ++bins[((int)floor(angle * 4 / M_PI) + 8) % 8];
        assert(!profile_reset("spatial-fast", seed));
        assert(!memcmp(jammer, profile_state.jammer, sizeof jammer));
    }
    for (int k = 0; k < 8; ++k) assert(bins[k] > 400 && bins[k] < 640);
    assert(link.noise == noise && link.impulses == impulses && link.data == data);

    static const float variance[] = {2.4f, .2f, 1, .4f};
    assert(!profile_reset("unequal", 1337));
    for (int a = 0; a < 4; ++a) assert(fabs(profile_noise(a)*profile_noise(a) - variance[a]) < 1e-5);
    for (int os = 1; os <= 2; ++os) {
        ray_t ray[4];
        link.os = os;
        motion(ray, 80, .5f, .7f, 1);
        assert(!profile_reset("echoes", 1337));
        profile_motion(ray, 80, .5f, .7f);
        for (int a = 0; a < 4; ++a) {
            assert(ray[a].lag > 0 && ray[a].lag + 1 < TAP);
            assert(ray[a].fraction >= 0 && ray[a].fraction < 1);
            if (a) assert(ray[a].lag > ray[a-1].lag);
        }
        assert(!profile_reset("collinear", 1337));
        profile_motion(ray, 80, 0, .7f);
        double incident = 0, direct = 0;
        for (int a = 0; a < 4; ++a) direct += power(ray[a].direct);
        for (int a = 0; a < 4; ++a) {
            complex_t z = profile_interferer((complex_t){1, 0}, a, (complex_t){0, 0});
            complex_t expected = profile_scale(ray[a].direct, 80/sqrt(direct));
            assert(hypot(z.i-expected.i, z.q-expected.q) < .001);
            incident += power(z);
        }
        assert(fabs(incident - 6400) < .01);
    }
}

static void check_isolation(void) {
    static uint8_t clean[RF_CAPACITY], first[RF_CAPACITY];
    const char *profiles[] = {"standard", "unequal", "fast", "fast600", "spatial",
                              "spatial-fast", "echoes", "collinear", "flight-open",
                              "flight-forest", "flight-urban", "flight-race"};
    for (unsigned i = 0; i < sizeof profiles / sizeof *profiles; ++i) {
        for (int pass = 0; pass < 3; ++pass) {
            rf_reset(0, 1337, 20);
            rf_array_start(0);
            assert(!profile_reset(profiles[i], 1337));
            int n = pass ? rf_field(picture, phase, reference, 12, .5f, .75f, 1, 30, 0, 0)
                         : rf_field(picture, phase, reference, 60, 0, 0, 0, 0, 0, 0);
            assert(n == 256256 && !memcmp(phase, rf_trial, n));
            if (!i && !pass) memcpy(clean, reference, n);
            assert(!memcmp(clean, reference, n));
            if (!pass) assert(!memcmp(phase, clean, n));
            if (pass == 1) memcpy(first, phase, n);
            if (pass == 2) assert(!memcmp(phase, first, n) && memcmp(phase, clean, n));
        }
    }
}

/* Write a decodable raw recording with sequence wrap, a 1 ms omission and
 * short final packets. IQ8X4 stores one four-arm record per decoder sample
 * in both bandwidths. No phase archive or combined samples are accepted. */
enum { FIELDS = 7, LOST = 15360 };
static void write_capture(const char *path) {
    FILE *f = fopen(path, "wbx");
    assert(f);
    uint16_t seq = 65534;
    rf_reset(0, 1337, 10);
    ray_t r[4];
    motion(r, 80, 0, 0, 0);
    for (int field = 0; field < FIELDS; ++field) {
        int n = channel_field(picture, fm, 60, 0, 0, 0, 1);
        int gap = field == 3 ? LOST : 0;
        for (int j = gap; j < n; j += BLOCK) {
            int m = n - j > BLOCK ? BLOCK : n - j;
            uint8_t h[] = {'I','Q','P','1', seq,seq>>8, IQP_FMT_IQ8X4 | (gap ? IQP_FMT_PAUSE : 0),
                           0, m,m>>8, 0,0, gap,gap>>8,0,0};
            ++seq;
            gap = 0;
            uint8_t buf[8 * BLOCK];
            for (int k = 0; k < m; ++k) {
                complex_t tx = phasor(16 * fm[j+k], 1);
                for (int a = 0; a < 4; ++a) {
                    uint32_t iq = pack(rotate(tx, r[a].direct));
                    buf[8*k + 2*a] = iq;
                    buf[8*k + 2*a+1] = iq >> 8;
                }
            }
            assert(fwrite(h, sizeof h, 1, f) == 1);
            assert(fwrite(buf, 8, m, f) == (size_t)m);
        }
    }
    assert(!fclose(f));
}

static void check_replay(const char *path, int mhz) {
    rf_reset(0, 1337, mhz);
    rf_array_start(0);
    assert(!replay_open_mode(path, mhz, 0));
    uint32_t lost;
    int n, count = 0, gaps = 0;
    while ((n = replay_next(phase, &lost)) > 0) {
        assert(!memcmp(phase, rf_trial, n));
        if (lost) {
            assert(lost == LOST && count == 3 * 256256);
            ++gaps;
        }
        count += n;
    }
    assert(!n && gaps == 1 && count == FIELDS * 256256 - LOST);
    replay_close();
}

int main(int argc, char **argv) {
    assert(argc == 2);
    for (int i = 0; i < 640 * 240; ++i)
        memset(picture + 4*i, (i % 640) / 80 * 35, 3);
    check_profiles();
    check_isolation();
    write_capture(argv[1]);
    check_replay(argv[1], 10);
    check_replay(argv[1], 20);
    puts("Profile dynamics, isolation and IQ8X4 phase parity passed");
    return 0;
}

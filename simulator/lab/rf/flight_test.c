// SPDX-License-Identifier: AGPL-3.0-or-later
/* Inspect the propagation model here, separately from the trial interface. */
#include <assert.h>
#include "rf.c"

static const char *const scenes[] = {"flight-open", "flight-forest", "flight-urban", "flight-race"};
static uint8_t picture[288*640*4], signal[RF_CAPACITY], reference[RF_CAPACITY];
static uint8_t expected[RF_CAPACITY], clean[RF_CAPACITY];

static double energy(complex_t z) {
    return z.i*z.i + z.q*z.q;
}

static double distance2(complex_t u, complex_t v) {
    return energy((complex_t){u.i-v.i, u.q-v.q});
}

/* Probe complete routes with a sparse absolute clock. A fresh evaluation
 * of the same knot must agree with the incremental renderer. */
static void geometry(const char *scene) {
    rf_reset(0, 1337, 10);
    assert(!profile_reset(scene, 1337));
    double minimum = 1e9, maximum = 0;
    for (int t = 0; t < 1000; ++t) {
        link.time = (uint64_t)t * (RATE/50);
        link.os = 1;
        flight_update(80, .6f, .55f);
        flight_knot_t old = flight.last;
        link.time += FLIGHT_KNOT;
        flight_update(80, .6f, .55f);
        assert(!memcmp(&old, &flight.first, sizeof old));
        link.os = 2;
        flight_knot_t wide;
        flight_knot(&wide, link.time, 80, .6f, .55f);
        assert(!memcmp(old.path, wide.path, sizeof old.path));
        for (int j = 0; j < 3; ++j) {
            assert(wide.lag[j] > 0 && wide.lag[j] < TAP-2);
            assert(wide.lag[j] == 2*old.lag[j]);
        }
        assert(old.lag[0] < 1 && old.lag[1] > old.lag[0] && old.lag[2] > old.lag[0]);
        double power = 0;
        for (int a = 0; a < 4; ++a) {
            power += energy(old.path[0][a]);
            for (int j = 0; j < 4; ++j) {
                assert(isfinite(energy(old.path[j][a])));
                assert(energy(old.path[j][a]) > 0);
            }
        }
        minimum = fmin(minimum, power);
        maximum = fmax(maximum, power);
    }
    assert(maximum > 1.25 * minimum);
    /* A change of controls cannot blend in a cached previous echo. */
    link.time += FLIGHT_KNOT;
    flight_update(40, 0, 0);
    for (int j = 1; j < 4; ++j)
        for (int a = 0; a < 4; ++a)
            assert(!energy(flight.first.path[j][a]) && !energy(flight.last.path[j][a]));
}

static void events(const char *scene) {
    rf_reset(0, 1337, 20);
    assert(!profile_reset(scene, 1337));
    flight_update(80, .5f, .5f);
    uint32_t first = link.data, second = flight.data;
    complex_t zero = {0, 0}, one = {1, 0};
    flight_sample(0, 0, 1, 1);
    assert(first == link.data && second != flight.data);
    second = flight.data;
    complex_t event = adjacent(1, 1);
    assert(first != link.data && second == flight.data);
    double separate = 0;
    for (int a = 0; a < 4; ++a) {
        complex_t u = flight_receive(a, zero, 0, event, 1, 0, 0);
        complex_t v = flight_receive(a, zero, 0, event, 0, 1, 0);
        complex_t both = flight_receive(a, zero, 0, event, 1, 1, 0);
        assert(energy(u) && energy(v) && distance2(add(u, v), both) < 1e-6);
        assert(!energy(flight_receive(a, zero, 0, one, 0, 0, 0)));
        /* The two signatures are linearly independent for this seed. */
        separate += distance2(rotate(flight.first.steering[0][a], flight.first.steering[1][0]),
                              rotate(flight.first.steering[1][a], flight.first.steering[0][0]));
    }
    assert(separate > .001);
    assert(pack((complex_t){1000,-1000}) == 0x807f);
}

static void replay(const char *scene, int pal, int mhz) {
    int count = 0;
    for (int pass = 0; pass < 4; ++pass) {
        unsigned seed = pass == 3 ? 1338 : 1337;
        rf_reset(pal, seed, mhz);
        assert(!profile_reset(scene, seed));
        /* A changing camera clock makes the next field begin between
         * channel knots. Restarting the transmitter must preserve motion. */
        float depth = pass == 0 ? 0 : .6f;
        int first = rf_field(picture, signal, reference, pass ? 12 : 60, depth, depth, depth, 0, 75, 0);
        int n = rf_field(picture, signal, reference, pass ? 12 : 60, depth, depth, depth, 0, 75, 1);
        assert(first > 0 && n > first && n <= RF_CAPACITY);
        assert(link.time == (uint64_t)(first+n));
        if (!pass) {
            count = n;
            assert(!memcmp(signal, reference, n));
            memcpy(clean, reference, n);
        } else {
            assert(n == count && !memcmp(clean, reference, n) && memcmp(signal, reference, n));
            if (pass == 1) memcpy(expected, signal, n);
            if (pass == 2) assert(!memcmp(expected, signal, n));
            if (pass == 3) assert(memcmp(expected, signal, n));
        }
    }
}

int main(void) {
    for (int i = 0; i < 288*640; ++i) memset(picture+4*i, (i%640)/80*35, 3);
    for (unsigned i = 0; i < sizeof scenes / sizeof *scenes; ++i) {
        geometry(scenes[i]);
        events(scenes[i]);
        for (int pal = 0; pal < 2; ++pal)
            for (int mhz = 10; mhz <= 20; mhz += 10) replay(scenes[i], pal, mhz);
        printf("%s geometry, dual events, replay and reference isolation passed\n", scenes[i]);
    }
    return 0;
}

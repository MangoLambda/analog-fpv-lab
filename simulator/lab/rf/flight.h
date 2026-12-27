// SPDX-License-Identifier: AGPL-3.0-or-later
/* Deterministic moving-channel model. Positions in metres, rates in Hz,
 * angles in radians. Only the impaired ADC stream leaves the generator. */
#ifndef SIM_LAB_RF_FLIGHT_H
#define SIM_LAB_RF_FLIGHT_H

typedef struct {
    double range, along, across, turn, height, climb, bank, agility;
    double shadow, shadow_hz, ground, wall, far;
} flight_route_t;

static const flight_route_t routes[] = {
    /* range dx  dy   Hz     h   dz    bank   Hz   shadow Hz   ground wall far */
    {72, 26, 39, .075, 17,   7,  .42, .63, .16,  .8, .94, .22, .12},
    {37, 12, 15, .130,  5, 1.8,  .76, 1.5, .82, 5.1, .55, .55, .41},
    {54, 19, 24, .110, 13,   6,  .63, 1.1, .68, 2.4, .43, .84, .56},
    {25, 12, 14, .260,  3, 1.6, 1.27, 3.1, .46, 4.7, .75, .65, .32}
};

enum { FLIGHT_KNOT = 64, FLIGHT_SCATTER = 6 };
typedef struct {
    complex_t path[4][4]; /* direct + diffuse, ground image, wall image, remote scatter */
    complex_t steering[2][4];
    double lag[3];
} flight_knot_t;
static struct {
    double start[8], theta[FLIGHT_SCATTER], phase[FLIGHT_SCATTER], carrier;
    float noise[4], skew[4], imbalance[4];
    complex_t delayed[3], second;
    flight_knot_t first, last;
    uint64_t next;
    float level, echo, fade;
    uint32_t data, nco, start2;
    float fraction;
} flight;

static double flight_draw(uint32_t *state) {
    return rnd(state) * 0x1p-32;
}

static void flight_reset(unsigned seed) {
    memset(&flight, 0, sizeof flight);
    uint32_t r = seed ^ 0xdb28f6adu;
    if (!r) r = 1;
    for (int k = 0; k < 8; ++k) flight.start[k] = 2*M_PI*flight_draw(&r);
    for (int k = 0; k < FLIGHT_SCATTER; ++k) {
        flight.theta[k] = 2*M_PI*(k + flight_draw(&r))/FLIGHT_SCATTER;
        flight.phase[k] = 2*M_PI*flight_draw(&r);
    }
    flight.carrier = 2400 * (flight_draw(&r) - .5);
    for (int a = 0; a < 4; ++a) {
        flight.noise[a] = .86 + .28 * flight_draw(&r);
        flight.skew[a] = .05 * (flight_draw(&r) - .5);
        flight.imbalance[a] = .08 * (flight_draw(&r) - .5);
    }
    flight.data = rnd(&r);
    flight.start2 = rnd(&r) % 117760;
}

static double flight_distance(double x, double y, double z) {
    return sqrt(x*x + y*y + z*z);
}

/* Four elements on a small rectangular panel. Orthogonal leakage keeps
 * a linearly polarized voltage projection from producing perfect nulls. */
static complex_t flight_polarization(int a, double tilt) {
    double delta = tilt + ((a == 0 || a == 3) ? .50 : -.50);
    return (complex_t){cos(delta), .37 * sin(delta)};
}

static complex_t flight_element(int a, double side, double vertical, complex_t pol) {
    const double y = (a & 1) ? .049 : -.049, z = (a & 2) ? .026 : -.026;
    double turn = (side*y + vertical*z) * (5806e6 / 299792458.);
    double gain = (.5 + ((a & 1) ? .08 : -.08) * side);
    return rotate(phasor((unsigned)(int)(LUT * turn), gain), pol);
}

/* Build the complex channel from absolute time. All antennas see the same
 * scatterers with different phases, polarization and directional gains. */
static void flight_knot(flight_knot_t *out, uint64_t sample, float level, float echo, float fade) {
    const flight_route_t *p = routes + (profile_state.kind - PROFILE_OPEN);
    const double *s = flight.start;
    double t = (double)sample / RATE, turn = 2*M_PI*p->turn*t, move = 2*M_PI*p->agility*t;
    double x = p->range + p->along * sin(turn + s[0]);
    double y = p->across * sin(.81*turn + s[1]);
    double h = p->height + p->climb * sin(1.34*turn + s[2]);
    double roll = p->bank * (.8*sin(move+s[3]) + .2*sin(2.31*move+s[4]));
    double pitch = .28 + .23*sin(.67*move+s[5]), yaw = turn + .43*sin(move+s[6]);
    double tilt = roll*cos(yaw) + pitch*sin(yaw);
    double head = .23*sin(.42*move+s[7]), c = cos(head), b = sin(head);
    double shade = .5 + .5*sin(2*M_PI*p->shadow_hz*t + s[6]);
    double direct = flight_distance(x, y, h-1.65);
    double voltage = level * p->range / direct;
    double los = (1 - fade*p->shadow*shade*shade*shade) * sqrt(1 - .47*fade*fade);
    double wall = 2*(p->across + 10) - y;
    complex_t pol[4];
    for (int a = 0; a < 4; ++a) pol[a] = flight_polarization(a, tilt);
    for (int j = 0; j < 4 + FLIGHT_SCATTER; ++j) {
        double dx = x, dy = y, dz = h - 1.65, extra = 0, phase = 0, strength = los;
        if (j == 1) {
            dz = -h - 1.65;
            strength = -echo * p->ground;
        } else if (j == 2) {
            dy = wall;
            strength = echo * p->wall;
            phase = s[3];
        } else if (j >= 3) {
            if (j == 3) {
                dx = -26; dy = 31; dz = 9;
                strength = echo * p->far;
                phase = s[2];
            } else {
                double theta = flight.theta[j-4];
                dx = 3*cos(theta); dy = 3*sin(theta); dz = .8;
                strength = fade * sqrt(.47 / FLIGHT_SCATTER);
                phase = flight.phase[j-4];
            }
            extra = flight_distance(x-dx, y-dy, h-1.65-dz);
        }
        double length = flight_distance(dx, dy, dz);
        double path = length + extra;
        double turns = flight.carrier*t - path * (5806e6 / 299792458.) + phase / (2*M_PI);
        complex_t wave = phasor((unsigned)((turns-floor(turns))*LUT), voltage * strength);
        if (j > 0 && j < 4)
            out->lag[j-1] = (path-direct) * (RATE / 299792458.) * link.os;
        for (int a = 0; a < 4; ++a) {
            complex_t g = flight_element(a, (dy*c-dx*b)/length, dz/length,
                                         j == 1 ? flight_polarization(a, -tilt) : pol[a]);
            complex_t v = rotate(wave, g);
            if (j < 4) out->path[j][a] = v;
            else out->path[0][a] = add(out->path[0][a], v);
        }
    }
    for (int i = 0; i < 2; ++i)
        for (int a = 0; a < 4; ++a)
            out->steering[i][a] = flight_element(a, sin(s[4+i]-head), .06, flight_polarization(a, s[i]));
}

static void flight_update(float level, float echo, float fade) {
    uint64_t start = link.time & ~(uint64_t)(FLIGHT_KNOT-1);
    /* Adjacent spans share their end point. Recalculate both ends when
     * controls change, including a clean acquisition or signal dropout. */
    if (start && start == flight.next && level == flight.level &&
        echo == flight.echo && fade == flight.fade)
        flight.first = flight.last;
    else
        flight_knot(&flight.first, start, level, echo, fade);
    flight_knot(&flight.last, start+FLIGHT_KNOT, level, echo, fade);
    flight.next = start + FLIGHT_KNOT;
    flight.level = level;
    flight.echo = echo;
    flight.fade = fade;
}

static inline complex_t flight_lerp(complex_t x, complex_t y, float f) {
    return (complex_t){x.i + f*(y.i-x.i), x.q + f*(y.q-x.q)};
}

static inline void flight_sample(unsigned tick, float echo, float interference, int second) {
    unsigned count = FLIGHT_KNOT * link.os;
    float f = (float)(tick & (count-1)) / count;
    flight.fraction = f;
    if (echo > 0) for (int i = 0; i < 3; ++i) {
        double d = flight.first.lag[i] + f*(flight.last.lag[i]-flight.first.lag[i]);
        if (d < 0) d = 0;
        if (d > TAP-2) d = TAP-2;
        unsigned lag = (unsigned)d;
        unsigned k = tick - lag;
        flight.delayed[i] = flight_lerp(link.delay[k & (TAP-1)], link.delay[(k-1) & (TAP-1)], d-lag);
    }
    if (second) {
        int dev = ((int)(rnd(&flight.data) >> 20) - 2048) / 10;
        flight.nco += (uint32_t)((-1160 + dev) * 2 / link.os);
        flight.second = phasor(flight.nco >> 1, 87 * interference);
    }
}

static inline complex_t flight_receive(int a, complex_t tx, int echoes, complex_t event,
                                       int primary, int second, int hit) {
    if (hit) return rotate(event, flight.first.steering[0][a]);
    complex_t u = {0, 0};
    for (int j = 0; j < (echoes ? 4 : 1); ++j) {
        complex_t h = flight_lerp(flight.first.path[j][a], flight.last.path[j][a], flight.fraction);
        u = add(u, rotate(j ? flight.delayed[j-1] : tx, h));
    }
    if (primary) u = add(u, rotate(event, flight.first.steering[0][a]));
    if (second) u = add(u, rotate(flight.second, flight.first.steering[1][a]));
    return u;
}

#endif

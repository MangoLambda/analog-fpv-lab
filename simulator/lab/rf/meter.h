// SPDX-License-Identifier: AGPL-3.0-or-later
/* Front end to the last experimental stage, separate from the row model. */
#include <time.h>

/* Upper edges in 100 ns units, then successively double the step.
 * A scheduler stall beyond the fine bins must not turn p99 into max. */
enum { ARRAY_FINE = 8192, ARRAY_BINS = ARRAY_FINE + 40 * 256 };
typedef struct {
    uint64_t bins[ARRAY_BINS], blocks, samples, ns, active, peak;
} array_meter;
static array_meter cost[2];

#ifdef LAB_ARRAY_METRICS
/* Bits 1, 2, 4, 8, 16 mean all estimates ready, FS-MRC applied,
 * MVDR applied, MMSE applied and motion veto. Count intersections here,
 * before averaging, so different blocks cannot imply joint activity. */
static struct {
    unsigned long long estimated, fs, mvdr, mmse, joint, veto;
#ifdef LAB_RF_STATE
    unsigned long long soft_fm, sync_enabled, rows_enabled;
#endif
} activity;

static void meter_activity(uint32_t mask) {
    activity.estimated += (mask & 1) != 0;
    activity.fs += (mask & 2) != 0;
    activity.mvdr += (mask & 4) != 0;
    activity.mmse += (mask & 8) != 0;
    activity.joint += (mask & 14) == 14;
    activity.veto += (mask & 16) != 0;
#ifdef LAB_RF_STATE
    activity.soft_fm += (mask & 32) != 0;
    activity.sync_enabled += (mask & 64) != 0;
    activity.rows_enabled += (mask & 128) != 0;
#endif
}
#endif

static uint64_t meter_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

void rf_array_clear(void) {
    memset(cost, 0, sizeof cost);
#ifdef LAB_ARRAY_METRICS
    memset(&activity, 0, sizeof activity);
#endif
}

static void meter_record(int b, uint64_t begin, int count, int changed) {
    uint64_t ns = meter_now() - begin;
    array_meter *m = &cost[b];
    m->blocks++;
    m->ns += ns;
    if (ns > m->peak) m->peak = ns;
    m->samples += count;
    m->active += changed != 0;
    uint64_t bin = (ns + 99) / 100;
    if (bin >= ARRAY_FINE) {
        uint64_t tail = bin - ARRAY_FINE;
        unsigned group = 0;
        while (tail >= 256 && group < 39) {
            tail = (tail - 256) / 2;
            group++;
        }
        bin = ARRAY_FINE + group * 256 + (tail < 256 ? tail : 255);
    }
    m->bins[bin]++;
}

int rf_array_report(void) {
    FILE *f = fopen("antenna.csv", "w");
    if (!f) return -1;
    fputs("path,blocks,samples,total_us,active_blocks,p99_us,max_us,includes_phase\n", f);
    for (int k = 0; k <= 1; ++k) {
        array_meter *m = &cost[k];
        uint64_t n = 0;
        int bin = 0;
        for (; bin < ARRAY_BINS; bin++)
            if ((n += m->bins[bin]) * 100 >= m->blocks * 99) break;
        uint64_t upper = bin;
        if (bin >= ARRAY_FINE) {
            int group = (bin - ARRAY_FINE) / 256;
            uint64_t step = UINT64_C(1) << group;
            upper = ARRAY_FINE + 256 * (step - 1) + ((bin - ARRAY_FINE) % 256 + 1) * step - 1;
        }
#if defined(LAB_CHANNEL_FILTER) || defined(LAB_PHASE_REPAIR)
        const int includes_phase = 1;
#else
        const int includes_phase = 0;
#endif
        fprintf(f, "%c,%llu,%llu,%.3f,%llu,%.3f,%.3f,%d\n", 'A' + k,
                (unsigned long long)m->blocks, (unsigned long long)m->samples, m->ns / 1000.,
                (unsigned long long)m->active,
                upper * 100 < m->peak ? upper / 10. : m->peak / 1000., m->peak / 1000., includes_phase);
    }
    int bad = ferror(f);
    if (fclose(f) || bad) return -1;
#ifdef LAB_ARRAY_METRICS
    f = fopen("trial.csv", "w");
    if (!f) return -1;
    fputs("estimated,fs,mvdr,mmse,joint,veto", f);
#ifdef LAB_RF_STATE
    fputs(",soft_fm,sync_enabled,rows_enabled", f);
#endif
    fprintf(f, "\n%llu,%llu,%llu,%llu,%llu,%llu", activity.estimated, activity.fs,
            activity.mvdr, activity.mmse, activity.joint, activity.veto);
#ifdef LAB_RF_STATE
    fprintf(f, ",%llu,%llu,%llu", activity.soft_fm, activity.sync_enabled, activity.rows_enabled);
#endif
    fputc('\n', f);
    bad = ferror(f);
    if (fclose(f) || bad) return -1;
#endif
    return 0;
}

#ifndef FYG8_METER_H
#define FYG8_METER_H
#include <stdint.h>

/* Single owner, initialized to zero. A failed read ends this stream. */
struct meter {
    int zone[17];
    unsigned seen, samples, failed;
    uint64_t last;
};
struct reading {
    uint64_t ms;
    unsigned mc[17], khz[3][3];
};
enum fault { OK, TOPOLOGY, THERMAL, POLICY, TOO_HOT, STALE, LATCHED };
enum fault discover(struct meter *);
enum fault sample(struct meter *, struct reading *, int warming, int policy_due);
#endif

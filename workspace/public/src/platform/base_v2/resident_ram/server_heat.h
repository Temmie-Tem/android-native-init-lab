/* Shared by the kernel policy, the RAM station and the storage observer. */
#ifndef S4_HEAT_H
#define S4_HEAT_H
#define S4_CPU_STOP_MC 70000
#define S4_CPU_DRAIN_MC 68000
#define S4_LEGACY_MC 65000
#define S4_CONFIRM 3
#define S4_POLL_MS 50
#define S4_DRAIN_MS 10000
#define S4_FIRST_MC 50000
#define S4_STEP_MC 4000
#define S4_RELEASE_MC 47000
#define S4_PRIME_KHZ 1800000U

static inline unsigned s4_target(unsigned old, int peak, int complete, int release)
{
    if (!complete || peak >= S4_FIRST_MC + 3*S4_STEP_MC) return 4;
    if (peak >= S4_FIRST_MC) {
        unsigned target = 1 + (peak - S4_FIRST_MC) / S4_STEP_MC;
        return target > old ? target : old;
    }
    return old && peak < S4_RELEASE_MC && release ? old - 1 : old;
}

static inline unsigned s4_ceiling(unsigned lo, unsigned hi, unsigned level, int prime)
{
    static const unsigned pct[] = {100, 60, 35, 15, 0};
    unsigned top = lo + (hi-lo)*pct[level]/100;
    return prime && top > S4_PRIME_KHZ ? S4_PRIME_KHZ : top;
}
#endif

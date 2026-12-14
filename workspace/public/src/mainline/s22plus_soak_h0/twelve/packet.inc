/* Fixed ARM64 little-endian frame. Same footprint for the short fault
 * rehearsal, rollover test and full run. Every unused slot stays zero. */
struct long_sample {
    uint32_t ms;
    uint16_t peak, policy[3][3];
    uint64_t chunks;
};
struct long_meter { uint32_t begin, end; int32_t processed, deci; };
struct cpu_trace {
    uint32_t begin, stop_ms, end, window, busy_ms[8], scans;
    uint16_t mode, error, zones, longest_gap, count, workers, meters, reserved;
    uint16_t range[3][4], peak[17], irq[2][3], first, meter_error, health_checks;
    struct long_meter battery[721];
    struct long_sample rows[4322];
};
_Static_assert(sizeof(struct long_sample)==32 && sizeof(struct cpu_trace)==149984,
               "long record layout");

/* Fixed little-endian, one way measurement. Cumulative CPU 0-3 blocks
 * sampled every ten seconds. Times are boot-relative milliseconds. */
struct long_sample {
    uint32_t ms, chunks;
    uint16_t peak, policy[3][3]; /* requested, driver and ceiling, in 100 kHz */
};
struct long_meter {
    uint32_t begin, end;
    int32_t processed, deci;
};
struct cpu_trace {
    uint32_t begin, stop_ms, end, window, busy_ms[8];
    uint16_t mode, error, zones, scans, longest_gap, count, workers, meters;
    uint16_t range[3][4], peak[17], irq[2][3], first, meter_error, health_checks;
    struct long_meter battery[11];
    struct long_sample rows[62];
};
_Static_assert(sizeof(struct long_sample)==28,"long row");
_Static_assert(sizeof(struct cpu_trace)==2052,"long trace");

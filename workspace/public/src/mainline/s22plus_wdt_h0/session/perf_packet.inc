/* Binary packet is local only, between two copies of the same static init. */
struct perf_row {
    uint64_t at_ms, little_ns, big_ns, copy_ns, read_ns, digest;
    int io_error;
};
struct perf_packet {
    unsigned char tag;
    struct perf_row rows[5];
};
static struct perf_packet perf;

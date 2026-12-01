/* Only compiled into the prospective read-only composite. The dev_t comes
 * from the ext4 superblock actually claimed and re-read by the worker. */
#if !defined(G0Q_CENSUS_PATHS) || !defined(G0Q_NATIVE_CENSUS) || defined(G0Q_NATIVE_WRITE)
#error "read-only census component required"
#endif
static int handoff_partition(char *buf, const struct kernel_param *kp)
{
    u32 counters[G0Q_GATE_WORDS];
    static const u8 files_digest[] = {
        0x6e, 0x1d, 0x42, 0x68, 0xa6, 0x1d, 0xab, 0xa2,
        0x84, 0xec, 0x87, 0x87, 0xe4, 0x7f, 0xb5, 0x43,
        0x0e, 0xe2, 0x6c, 0xaf, 0x7d, 0x99, 0xc8, 0x6c,
        0xd6, 0x6b, 0x28, 0xd2, 0xdd, 0x26, 0x7b, 0x49
    };
    dev_t dev = 0;
    mutex_lock(&out_lock);
    if (!frozen && !out.rc && out.step == STEP_DONE && out.ro == 1 &&
        !out.census_rc && out.census.inspected == 9007 && !out.census.missing &&
        !out.census.critical_bad && out.census.changed == 3 && out.census.unknown_roots == 69 &&
        out.files_count == 6 && out.files_bytes == 3594691 &&
        !memcmp(out.files, files_digest, 32))
        dev = out.handoff_dev;
    mutex_unlock(&out_lock);
    g0q_gate_snapshot(counters);
    if (!MAJOR(dev) || counters[1]) return -ENODEV;
    return sysfs_emit(buf, "%u:%u\n", MAJOR(dev), MINOR(dev));
}
static const struct kernel_param_ops handoff_partition_ops = { .get = handoff_partition };
module_param_cb(handoff_partition, &handoff_partition_ops, NULL, 0400);

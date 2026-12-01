/* The kernel verifies the media. The only ext4 mount is made by RAM userspace. */
#if !defined(G0Q_CENSUS_PATHS) || !defined(G0Q_NATIVE_CENSUS) || defined(G0Q_NATIVE_WRITE)
#error "fixed read-only media identification required"
#endif
static int handoff_partition(char *buf, const struct kernel_param *kp)
{
	u32 gate[G0Q_GATE_WORDS];
	dev_t dev = 0;

	mutex_lock(&out_lock);
	if (!frozen && !out.rc && out.step == STEP_DONE && out.ro == 1 &&
	    !out.gpt_rc && !out.block_rc && !out.part_rc && !out.sb_rc)
		dev = out.handoff_dev;
	mutex_unlock(&out_lock);
	g0q_gate_snapshot(gate);
	if (!MAJOR(dev) || gate[1])
		return -ENODEV;
	return sysfs_emit(buf, "%u:%u\n", MAJOR(dev), MINOR(dev));
}
static const struct kernel_param_ops handoff_partition_ops = { .get = handoff_partition };
module_param_cb(handoff_partition, &handoff_partition_ops, NULL, 0400);

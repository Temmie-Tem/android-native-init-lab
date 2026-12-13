// SPDX-License-Identifier: GPL-2.0-only
/* One FYG8 guest snapshot at module init. No device, driver or control calls. */
#include <linux/arm-smccc.h>
#include <linux/cpu.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/utsname.h>
#include <linux/workqueue.h>

#define G0Q_CPUS 8
#define FYG8_STATUS ARM_SMCCC_CALL_VAL(ARM_SMCCC_FAST_CALL, ARM_SMCCC_SMC_32, \
				       ARM_SMCCC_OWNER_VENDOR_HYP, 0x0006)

struct snapshot {
	unsigned int cpu;
	struct arm_smccc_res uid, status;
};

static struct snapshot rows[G0Q_CPUS];
static unsigned int uid_mask, status_mask;
static const char *outcome;

/* The getter never issues firmware calls, including on a second sysfs read. */
static int get_result(char *buf, const struct kernel_param *kp)
{
	const char *why = smp_load_acquire(&outcome);
	int i, n;

	if (!why)
		return -EAGAIN;
	n = sysfs_emit(buf, "WSNAP1 %s uid=%02x status=%02x\n", why, uid_mask, status_mask);
	for (i = 0; i < G0Q_CPUS; i++) {
		const struct arm_smccc_res *u = &rows[i].uid, *s = &rows[i].status;

		n += sysfs_emit_at(buf, n, "cpu=%d uid=%016lx,%016lx,%016lx,%016lx "
				   "status=%016lx,%016lx,%016lx,%016lx\n", i,
				   u->a0, u->a1, u->a2, u->a3, s->a0, s->a1, s->a2, s->a3);
	}
	return n;
}

static const struct kernel_param_ops result_ops = { .get = get_result };
module_param_cb(result, &result_ops, NULL, 0444);

static long read_uid(void *data)
{
	struct snapshot *row = data;

	if (raw_smp_processor_id() != row->cpu)
		return -EXDEV;
	arm_smccc_smc(ARM_SMCCC_VENDOR_HYP_CALL_UID_FUNC_ID, 0, 0, 0, 0, 0, 0, 0, &row->uid);
	return raw_smp_processor_id() == row->cpu ? 0 : -EXDEV;
}

static long read_status(void *data)
{
	struct snapshot *row = data;

	if (raw_smp_processor_id() != row->cpu)
		return -EXDEV;
	arm_smccc_smc(FYG8_STATUS, 0, 0, 0, 0, 0, 0, 0, &row->status);
	return raw_smp_processor_id() == row->cpu ? 0 : -EXDEV;
}

/* work_on_cpu() is synchronous. Keep the entire online set stable across
 * both passes. Compare all four words, including the high bits. */
static const char *collect(void)
{
	unsigned int i;

	if (nr_cpu_ids < G0Q_CPUS || num_online_cpus() != G0Q_CPUS)
		return "SKIP_CPUS";
	for (i = 0; i < G0Q_CPUS; i++)
		if (!cpu_online(i))
			return "SKIP_CPUS";

	for (i = 0; i < G0Q_CPUS; i++) {
		const struct arm_smccc_res *u = &rows[i].uid;

		rows[i].cpu = i;
		if (work_on_cpu(i, read_uid, &rows[i]))
			return "UID_CPU_ERROR";
		uid_mask |= BIT(i);
		/* bd54bd19-1b57-370b-9b60-6f94e69d5354 in SMC32 register order. */
		if (u->a0 != 0x19bd54bd || u->a1 != 0x0b37571b ||
		    u->a2 != 0x946f609b || u->a3 != 0x54539de6)
			return "UID_MISMATCH";
	}
	for (i = 0; i < G0Q_CPUS; i++) {
		if (work_on_cpu(i, read_status, &rows[i]))
			return "STATUS_CPU_ERROR";
		status_mask |= BIT(i);
		if (rows[i].status.a0)
			return "STATUS_ERROR";
		if (rows[i].status.a1)
			return "NOT_DISABLED";
	}
	return "CLEAN";
}

static int __init g0q_snapshot_init(void)
{
	const char *method, *why = "SKIP_IMAGE";
	struct device_node *np;
	bool smc;

	if (!of_machine_is_compatible("samsung,g0q") ||
	    !of_machine_is_compatible("qcom,sm8450") ||
	    strcmp(init_utsname()->release, "7.2.11-g0q-ram-h0"))
		goto done;
	why = "SKIP_PSCI";
	np = of_find_node_by_path("/psci");
	if (!np)
		goto done;
	smc = of_device_is_available(np) &&
	      !of_property_read_string(np, "method", &method) && !strcmp(method, "smc");
	of_node_put(np);
	if (!smc)
		goto done;
	why = "SKIP_ABI";
	if (arm_smccc_get_version() != ARM_SMCCC_VERSION_1_0 ||
	    arm_smccc_1_1_get_conduit() != SMCCC_CONDUIT_NONE)
		goto done;
	cpus_read_lock();
	why = collect();
	cpus_read_unlock();
done:
	smp_store_release(&outcome, why);
	return 0;
}
module_init(g0q_snapshot_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("g0q FYG8 one-time guest UID and watchdog STATUS snapshot");

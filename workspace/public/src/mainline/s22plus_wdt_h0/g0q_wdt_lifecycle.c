// SPDX-License-Identifier: GPL-2.0-only
/* W12 only. Gate platform registration on the complete FYG8 snapshot.
 * This module issues UID and STATUS only. The separately loaded driver
 * attempts a stop during probe, before the coordinator opens the device. */
#include <linux/arm-smccc.h>
#include <linux/cpu.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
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

static bool registered;

static int get_result(char *buf, const struct kernel_param *kp)
{
	const char *why = smp_load_acquire(&outcome);
	const struct arm_smccc_res *u, *s;

	if (!why)
		return -EAGAIN;
	/* Masks include the first failed response. Only success has a valid
	 * final pair. Keep negative observations distinct from zero values. */
	if (!registered)
		return sysfs_emit(buf, "WREG2 %s uids=%02x states=%02x\n",
				  why, uid_mask, status_mask);
	u = &rows[G0Q_CPUS - 1].uid;
	s = &rows[G0Q_CPUS - 1].status;
	return sysfs_emit(buf, "WREG2 REGISTERED uids=%02x states=%02x "
			  "uid=%lx,%lx,%lx,%lx pre=%lu,%lu,%lu,%lu\n",
			  uid_mask, status_mask, u->a0, u->a1, u->a2, u->a3,
			  s->a0, s->a1, s->a2, s->a3);
}

static int get_status(char *buf, const struct kernel_param *kp)
{
	struct arm_smccc_res res;

	if (!smp_load_acquire(&outcome) || !registered)
		return sysfs_emit(buf, "CLOSED\n");
	arm_smccc_smc(FYG8_STATUS, 0, 0, 0, 0, 0, 0, 0, &res);
	return sysfs_emit(buf, "%lu %lu %lu %lu\n", res.a0, res.a1, res.a2, res.a3);
}

static const struct kernel_param_ops status_ops = { .get = get_status };
module_param_cb(status, &status_ops, NULL, 0444);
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

static int __init g0q_lifecycle_init(void)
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
	if (strcmp(why, "CLEAN"))
		goto done;
	if (uid_mask != 0xff || status_mask != 0xff) {
		why = "INCOMPLETE";
		goto done;
	}
	if (IS_ERR(platform_device_register_simple("gunyah-wdt", -1, NULL, 0))) {
		why = "REGISTER_ERROR";
		goto done;
	}
	registered = true;
	why = "REGISTERED";
done:
	smp_store_release(&outcome, why);
	return 0;
}
module_init(g0q_lifecycle_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("g0q FYG8 watchdog registration after eight UID and disabled-state checks");

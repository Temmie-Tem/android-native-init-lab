// SPDX-License-Identifier: GPL-2.0-only
/*
 * W1: register the upstream "gunyah-wdt" platform device on the bound g0q/FYG8 image only.
 *
 * Order (design section 1, row 1): raw vendor-hyp UID query, then one raw
 * STATUS 0x86000006(0,0) recorded BEFORE any binding. The device is registered
 * only when a0 == 0 and the watchdog is neither enabled (a1 bit 0) nor expired
 * (a1 bit 31). Unexpected pre-enabled state stops before binding.
 *
 * Read-only parameters:
 *   result  "WREG1 <outcome> uid=<r0>,<r1>,<r2>,<r3> pre=<a0>,<a1>,<a2>,<a3>"
 *   status  one fresh raw STATUS per read: "<a0> <a1> <a2> <a3>"
 * This module issues no CONTROL, SET_TIME or PING call. Opening the watchdog
 * device (upstream driver) is the only arming path.
 *
 * G0Q_WDT_MODEL (QEMU only): the SMC conduit is replaced by an in-module model of
 * the FYG8 ABI (CONTROL/STATUS/PING/SET_TIME with same-state CONTROL rejection),
 * exported as g0q_model_smc() for the upstream driver compiled with model_smc.h.
 * A modeled bite logs G0Q_WDT_MODEL_BITE and calls emergency_restart().
 */
#include <linux/arm-smccc.h>
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <linux/utsname.h>
#include <linux/uuid.h>
#ifdef G0Q_WDT_MODEL
#include <linux/hrtimer.h>
#include <linux/ktime.h>
#include <linux/reboot.h>
#include <linux/spinlock.h>
#endif

#define G0Q_HYP(id) ARM_SMCCC_CALL_VAL(ARM_SMCCC_FAST_CALL, ARM_SMCCC_SMC_32, ARM_SMCCC_OWNER_VENDOR_HYP, (id))
#define G0Q_WDT_CONTROL  G0Q_HYP(0x0005)
#define G0Q_WDT_STATUS   G0Q_HYP(0x0006)
#define G0Q_WDT_PING     G0Q_HYP(0x0007)
#define G0Q_WDT_SET_TIME G0Q_HYP(0x0008)

/* FYG8 hypvm.mbn vendor-hyp UID after smccc_res_to_uuid() (ML002). */
static const uuid_t g0q_fyg8_hyp_uuid = UUID_INIT(0xbd54bd19, 0x1b57, 0x370b,
						   0x9b, 0x60, 0x6f, 0x94, 0xe6, 0x9d, 0x53, 0x54);
#ifndef G0Q_WDT_RELEASE
#define G0Q_WDT_RELEASE "7.2.11-g0q-ram-h0"
#endif

static char result[160] = "WREG1 NOT_RUN";
module_param_string(result, result, sizeof(result), 0444);
static struct platform_device *g0q_wdt_dev;

#ifdef G0Q_WDT_MODEL
static bool model_pre_enabled;
module_param(model_pre_enabled, bool, 0400);
static DEFINE_SPINLOCK(model_lock);
static struct hrtimer model_bite;
static bool model_enabled, model_expired;
static u32 model_bite_ms = 0x8000;
static ktime_t model_last;

static enum hrtimer_restart model_fire(struct hrtimer *t)
{
	model_expired = true;
	pr_emerg("G0Q_WDT_MODEL_BITE elapsed_ms=%lld\n", ktime_ms_delta(ktime_get_boottime(), model_last));
	emergency_restart();
	return HRTIMER_NORESTART;
}

static void model_rearm(void)
{
	hrtimer_cancel(&model_bite);
	if (model_enabled)
		hrtimer_start(&model_bite, ms_to_ktime(model_bite_ms), HRTIMER_MODE_REL_PINNED);
}

void g0q_model_smc(unsigned long fn, unsigned long a1, unsigned long a2, struct arm_smccc_res *res)
{
	unsigned long flags;
	memset(res, 0, sizeof(*res));
	spin_lock_irqsave(&model_lock, flags);
	switch (fn) {
	case G0Q_WDT_CONTROL:
		if ((a1 & 2) != 2 || (!!(a1 & 1)) == model_enabled) { res->a0 = 1; break; }
		model_enabled = a1 & 1; model_last = ktime_get_boottime(); model_rearm();
		break;
	case G0Q_WDT_STATUS:
		res->a1 = (model_enabled ? 1 : 0) | (model_expired ? BIT(31) : 0);
		res->a2 = ktime_ms_delta(ktime_get_boottime(), model_last);
		break;
	case G0Q_WDT_PING:
		model_last = ktime_get_boottime(); model_rearm();
		break;
	case G0Q_WDT_SET_TIME:
		if (!a1 || !a2 || a1 > 0x8000 || a2 > 0x8000 || a1 > a2) { res->a0 = 1; break; }
		model_bite_ms = a2; model_last = ktime_get_boottime(); model_rearm();
		break;
	case ARM_SMCCC_VENDOR_HYP_CALL_UID_FUNC_ID:
		res->a0 = 0x19bd54bd; res->a1 = 0x0b37571b; res->a2 = 0x946f609b; res->a3 = 0x54539de6;
		break;
	default:
		res->a0 = SMCCC_RET_NOT_SUPPORTED;
	}
	spin_unlock_irqrestore(&model_lock, flags);
}
EXPORT_SYMBOL_GPL(g0q_model_smc);
#define g0q_smc(fn, a1, a2, res) g0q_model_smc((fn), (a1), (a2), (res))
#define g0q_uid(res) g0q_model_smc(ARM_SMCCC_VENDOR_HYP_CALL_UID_FUNC_ID, 0, 0, (res))
#define G0Q_MACHINE_OK() of_machine_is_compatible("linux,dummy-virt")
#else
#define g0q_smc(fn, a1, a2, res) arm_smccc_1_1_smc((fn), (a1), (a2), (res))
#define g0q_uid(res) arm_smccc_1_1_invoke(ARM_SMCCC_VENDOR_HYP_CALL_UID_FUNC_ID, (res))
#define G0Q_MACHINE_OK() (of_machine_is_compatible("samsung,g0q") && of_machine_is_compatible("qcom,sm8450"))
#endif

static int status_get(char *buf, const struct kernel_param *kp)
{
	struct arm_smccc_res res;

	g0q_smc(G0Q_WDT_STATUS, 0, 0, &res);
	return sysfs_emit(buf, "%lu %lu %lu %lu\n", res.a0, res.a1, res.a2, res.a3);
}
/* Readable only after the UID/image gate published a REGISTERED result. */
static bool status_open;
static int status_gated(char *buf, const struct kernel_param *kp)
{
	return status_open ? status_get(buf, kp) : sysfs_emit(buf, "CLOSED\n");
}
static const struct kernel_param_ops status_gated_ops = { .get = status_gated };
module_param_cb(status, &status_gated_ops, NULL, 0444);

static int __init g0q_wdt_reg_init(void)
{
	struct arm_smccc_res uid = {}, pre = {};
	const char *outcome;
	uuid_t got;

	if (!G0Q_MACHINE_OK() || strcmp(init_utsname()->release, G0Q_WDT_RELEASE)) {
		snprintf(result, sizeof(result), "WREG1 SKIP_IMAGE");
		return 0;
	}
#ifndef G0Q_WDT_MODEL
	if (arm_smccc_1_1_get_conduit() != SMCCC_CONDUIT_SMC) {
		snprintf(result, sizeof(result), "WREG1 SKIP_CONDUIT");
		return 0;
	}
#else
	hrtimer_setup(&model_bite, model_fire, CLOCK_BOOTTIME, HRTIMER_MODE_REL_PINNED);
	model_last = ktime_get_boottime();
	model_enabled = model_pre_enabled;
	model_rearm();
#endif
	g0q_uid(&uid);
	got = smccc_res_to_uuid(uid.a0, uid.a1, uid.a2, uid.a3);
	if (uid.a0 == SMCCC_RET_NOT_SUPPORTED || !uuid_equal(&got, &g0q_fyg8_hyp_uuid)) {
		outcome = "SKIP_UID";
		goto publish;
	}
	g0q_smc(G0Q_WDT_STATUS, 0, 0, &pre);	/* before any binding */
	if (pre.a0) {
		outcome = "STOP_STATUS_ERROR";
	} else if (pre.a1 & (BIT(0) | BIT(31))) {
		outcome = "STOP_PRE_ENABLED";
	} else {
		g0q_wdt_dev = platform_device_register_simple("gunyah-wdt", -1, NULL, 0);
		outcome = IS_ERR(g0q_wdt_dev) ? "REGISTER_ERROR" : "REGISTERED";
		if (IS_ERR(g0q_wdt_dev))
			g0q_wdt_dev = NULL;
		else
			status_open = true;
	}
publish:
	snprintf(result, sizeof(result), "WREG1 %s uid=%lx,%lx,%lx,%lx pre=%lu,%lu,%lu,%lu",
		 outcome, uid.a0, uid.a1, uid.a2, uid.a3, pre.a0, pre.a1, pre.a2, pre.a3);
	return 0;
}
module_init(g0q_wdt_reg_init);

/* No module_exit: the registration stays for the boot (no unload path). */
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("g0q FYG8 Gunyah watchdog registration (W1), H0");

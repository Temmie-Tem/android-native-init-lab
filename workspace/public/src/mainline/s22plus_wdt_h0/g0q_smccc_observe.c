// SPDX-License-Identifier: GPL-2.0-only
/* W12 observation only. The exported queries read the kernel's cached
 * discovery state. No firmware call, device registration or watchdog access. */
#include <linux/arm-smccc.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/utsname.h>

static char result[128] = "WPATH1 NOT_RUN";
module_param_string(result, result, sizeof(result), 0444);

static int __init g0q_smccc_observe_init(void)
{
	struct device_node *np;
	const char *method, *dt = "missing";
	u32 version;
	enum arm_smccc_conduit conduit;

	if (!of_machine_is_compatible("samsung,g0q") ||
	    !of_machine_is_compatible("qcom,sm8450") ||
	    strcmp(init_utsname()->release, "7.2.11-g0q-ram-h0")) {
		strscpy(result, "WPATH1 SKIP_IMAGE", sizeof(result));
		return 0;
	}

	np = of_find_node_by_path("/psci");
	if (np) {
		if (!of_device_is_available(np))
			dt = "disabled";
		else if (!of_property_read_string(np, "method", &method))
			dt = !strcmp(method, "smc") ? "smc" :
			     !strcmp(method, "hvc") ? "hvc" : "other";
		of_node_put(np);
	}

	version = arm_smccc_get_version();
	conduit = arm_smccc_1_1_get_conduit();
	snprintf(result, sizeof(result), "WPATH1 smccc=%08x conduit=%u dt=%s",
		 version, (unsigned int)conduit, dt);
	return 0;
}
module_init(g0q_smccc_observe_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("g0q FYG8 cached SMCCC and PSCI method observation");

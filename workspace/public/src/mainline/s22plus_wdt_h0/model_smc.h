/* QEMU model build only: forced include (-include) for an UNMODIFIED copy of
 * drivers/watchdog/gunyah_wdt.c. Every arm_smccc_1_1_smc() in the driver goes to
 * the FYG8 ABI model exported by g0q_gunyah_wdt_reg built with G0Q_WDT_MODEL. */
#include <linux/arm-smccc.h>
/* Parse the driver headers before the local SMC override. Some include RSI
 * helpers with different SMCCC argument counts. */
#include <linux/delay.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/watchdog.h>
void g0q_model_smc(unsigned long fn, unsigned long a1, unsigned long a2, struct arm_smccc_res *res);
#undef arm_smccc_1_1_smc
#define arm_smccc_1_1_smc(fn, a1, a2, res) g0q_model_smc((fn), (a1), (a2), (res))

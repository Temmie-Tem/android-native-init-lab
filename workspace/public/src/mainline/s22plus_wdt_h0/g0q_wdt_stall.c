// SPDX-License-Identifier: GPL-2.0-only
/*
 * W3 only: one controlled RAM-only IRQ-off stall on the calling CPU.
 *
 * The RAM coordinator loads this module only after the host's single fresh
 * experiment permit for this boot was verified, the watchdog is enabled
 * (STATUS a1 bit 0) and the in-kernel lockup panic paths were disabled through
 * /proc/sys/kernel/watchdog so the hypervisor bite is the only reset path.
 * The caller pins itself to one CPU first. module init never returns.
 *
 * Parameter "arm" must equal the fixed literal below; any other value (or a
 * missing one) refuses with -EPERM and touches nothing. There is no storage,
 * MMIO, SMC or bus access here.
 */
#include <linux/irqflags.h>
#include <linux/module.h>
#include <linux/preempt.h>
#include <linux/printk.h>
#include <linux/smp.h>
#include <linux/string.h>

static char arm[32];
module_param_string(arm, arm, sizeof(arm), 0400);

static int __init g0q_wdt_stall_init(void)
{
	if (strcmp(arm, "W3-IRQOFF-STALL-ONE-CPU"))
		return -EPERM;
	preempt_disable();
	pr_emerg("G0Q_WDT_STALL cpu=%d\n", smp_processor_id());
	local_irq_disable();
	for (;;)
		cpu_relax();
	return 0;
}
module_init(g0q_wdt_stall_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("g0q W3 IRQ-off single-CPU stall, H0");

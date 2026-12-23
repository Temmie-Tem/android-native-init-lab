// SPDX-License-Identifier: GPL-2.0
/* virt only. The forced tty0 console is invisible to the serial harness.
 * Emit the panic reason on the emulated PL011, with no reboot of our own. */
#include <linux/module.h>
#include <linux/of_address.h>
#include <linux/panic_notifier.h>
#include <linux/delay.h>

static void __iomem *serial;
static int fault;
module_param(fault, int, 0400);

static int report(struct notifier_block *nb, unsigned long event, void *reason)
{
	char line[160];
	int i, n = scnprintf(line, sizeof(line), "L1 panic %s\n", (char *)reason);

	for (i = 0; i < n; i++)
		writeb(line[i], serial);
	return NOTIFY_DONE;
}

static struct notifier_block listener = { .notifier_call = report };

static int __init induce(void)
{
	struct device_node *node;
	int rc;

	if (!of_machine_is_compatible("linux,dummy-virt") || num_online_cpus() != 2)
		return -ENODEV;
	node = of_find_compatible_node(NULL, NULL, "arm,pl011");
	if (!node)
		return -ENODEV;
	serial = of_iomap(node, 0);
	of_node_put(node);
	if (!serial)
		return -ENODEV;
	rc = atomic_notifier_chain_register(&panic_notifier_list, &listener);
	if (rc)
		return rc;
	if (fault == 1)
		panic("L1 direct");
	if (fault == 2) {
		preempt_disable();
		mdelay(45000);
		preempt_enable();
	}
	if (fault == 3) {
		/* Stop just this virtual CPU's timer. The buddy must detect it. */
		local_irq_disable();
		mdelay(45000);
		local_irq_enable();
	}
	return 0;
}
module_init(induce);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("L1 QEMU virt-only panic and lockup fixture");

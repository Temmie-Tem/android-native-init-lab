// SPDX-License-Identifier: GPL-2.0-only
#include <linux/of_irq.h>
#include <linux/irq.h>
/* Bind only this worker. Do not rewrite IRQ masks or guardian policy. */
int y5_isolate(void);
int y5_isolate(void)
{
#if !MODEL
	static int irq, last = -1;
	const struct cpumask *usb;
	int cpu, guard;
	if (!irq) {
		struct device_node *np = of_find_node_by_path("/soc@0/usb@a6f8800/usb@a600000");
		int n = np ? of_irq_get(np, 0) : -ENODEV;

		of_node_put(np);
		if (n <= 0)
			return -ENODEV;
		irq = n;
	}
	usb = irq_get_effective_affinity_mask(irq);
	if (!usb || cpumask_empty(usb) || !READ_ONCE(owner))
		return -ENODEV;
	guard = task_cpu(owner);
	for (cpu = nr_cpu_ids - 1; cpu > 0; --cpu)
		if (cpu_online(cpu) && !cpumask_test_cpu(cpu, usb) && cpu != guard)
			break;
	if (!cpu || (last != cpu && set_cpus_allowed_ptr(current, cpumask_of(cpu))))
		return -EBUSY;
	if (raw_smp_processor_id() != cpu || task_cpu(owner) == cpu ||
	    cpumask_test_cpu(cpu, usb))
		return -EBUSY;
	if (last != cpu)
		y2q_ufs_note("worker_cpu=%d guardian_cpu=%d usb_irq=%d\n", cpu, guard, irq);
	last = cpu;
#endif
	return 0;
}

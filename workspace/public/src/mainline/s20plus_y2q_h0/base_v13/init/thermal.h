// SPDX-License-Identifier: GPL-2.0
#include <linux/pm_qos.h>
static unsigned int cooling;
static unsigned long cooling_since;
static unsigned long last_step, minimum_until;
static struct freq_qos_request qos[DOMAINS];
static bool ready_for_qos;

static void apply_ceiling(struct work_struct *work);
static DECLARE_WORK(update_limits, apply_ceiling);

/* Never wait for CPUFreq in the sensor or PID 1 path. */
static void apply_ceiling(struct work_struct *work)
{
	unsigned int i, level = READ_ONCE(cooling);

	for (i = 0; i < DOMAINS; i++) {
		struct domain *d = domains + i;
		u32 index = !level && smp_load_acquire(&limits_ready) &&
			smp_load_acquire(&bandwidth_ready) ? d->count - 1 :
			(d->low_count - 1) * (5 - level) / 5;
		u32 khz = d->table[index].frequency;
		int rc;

		if (!freq_qos_request_active(&qos[i]))
			continue;
		rc = freq_qos_update_request(&qos[i], khz);
		pr_info("Y2Q_LIMIT domain=%u level=%u cap=%u result=%d\n", i, level, khz, rc);
	}
}

static void install_limits(void)
{
	unsigned int i;
	unsigned int installed = 0;

	pr_info("Y2Q_LIMIT start\n");
	for (i = 0; i < DOMAINS; i++) {
		struct domain *d = domains + i;
		struct cpufreq_policy *p = cpufreq_cpu_get(cpumask_first(&d->mask));

		if (!p)
			continue;
		if (p->driver_data == d && d->count &&
		    freq_qos_add_request(&p->constraints, &qos[i], FREQ_QOS_MAX,
					 d->table[d->low_count - 1].frequency) >= 0)
			installed++;
		cpufreq_cpu_put(p);
	}
	if (installed) {
		smp_store_release(&limits_ready, installed == DOMAINS);
		smp_store_release(&ready_for_qos, true);
		schedule_work(&update_limits);
	}
	pr_info("Y2Q_LIMIT installed=%d\n", installed);
}

static void manage_heat(int peak, bool complete)
{
	unsigned int old = READ_ONCE(cooling), level = old;
	unsigned long now = jiffies;

	if (peak >= 68000) {
		if (!minimum_until || time_after_eq(now, minimum_until))
			pr_warn("Y2Q_LIMIT minimum hold_ms=1000 peak=%d\n", peak);
		minimum_until = now + HZ;
	}
	if (peak >= 66000)
		level = 5;
	else if (peak >= 58000 && (!old || time_after_eq(now, last_step + HZ)))
		level = max(old, 1U + (peak - 58000) / 2000);
	else if (complete && peak < 54000 && old && time_after_eq(now, last_step + 2 * HZ) &&
		 (!minimum_until || time_after_eq(now, minimum_until)))
		level--;
	if (old == level)
		return;
	last_step = now;
	if (!old && level)
		WRITE_ONCE(cooling_since, now);
	smp_store_release(&cooling, level);
	if (smp_load_acquire(&ready_for_qos))
		schedule_work(&update_limits);
}

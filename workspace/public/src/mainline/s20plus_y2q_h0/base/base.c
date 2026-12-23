// SPDX-License-Identifier: GPL-2.0
/* Built only into the y2q RAM kernels. Only the dummy HCD kernel has fixtures. */
#include <linux/clk.h>
#include <linux/cpufreq.h>
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/iopoll.h>
#include <linux/kthread.h>
#include <linux/mm.h>
#include <linux/memory_hotplug.h>
#include <linux/of_address.h>
#include <linux/of_clk.h>
#include <linux/of_reserved_mem.h>
#include <linux/thermal.h>
#include <linux/timekeeping.h>

#define MODEL IS_ENABLED(CONFIG_USB_DUMMY_HCD)
#define SENSORS 14
#define AGE_MS 700
static int sample[SENSORS];
static unsigned long last_good;
static bool stopped;
static DECLARE_COMPLETION(armed);

static bool fresh(void)
{
	unsigned long last = smp_load_acquire(&last_good);

	return last && time_before(jiffies, last + msecs_to_jiffies(AGE_MS)) &&
		!READ_ONCE(stopped);
}

#if MODEL
static bool fault(const char *name)
{
	return of_property_read_bool(of_root, name);
}

/* Virtual, non-resetting timer only. There is no APSS access in either kernel. */
static unsigned long last_pet;
static int pet_test(void *unused)
{
	unsigned long last;

	pr_info("Y2Q_TEST watchdog start\n");
	for (;;) {
		msleep(100);
		last = READ_ONCE(last_pet);
		if (last && time_after_eq(jiffies, last + 30 * HZ)) {
			pr_info("Y2Q_TEST watchdog expired after_ms=%u\n",
				jiffies_to_msecs(jiffies - last));
			return 0;
		}
	}
}
#endif

/* The guardian never enters MMIO, a thermal lock, or a probe. */
static ssize_t health_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	if (task_tgid_nr(current) != 1)
		return -EPERM;
	if (!completion_done(&armed))
		complete_all(&armed);
	if (!READ_ONCE(last_good) && !READ_ONCE(stopped))
		return sysfs_emit(buf, "wait\n");
	if (!fresh()) {
		WRITE_ONCE(stopped, true);
		return sysfs_emit(buf, "stop\n");
	}
#if MODEL
	if (fault("lab,pet-stop") && ktime_get_seconds() < 6)
		WRITE_ONCE(last_pet, jiffies);
#endif
	return sysfs_emit(buf, "ok\n");
}
static struct kobj_attribute health_attr = __ATTR(y2q_health, 0400, health_show, NULL);

#include "epss.h"
#include "heap.h"

static int temperature(struct thermal_zone_device *tz, int *mc)
{
	int *value = thermal_zone_device_priv(tz);

	if (!fresh())
		return -ENODATA;
	*mc = READ_ONCE(*value);
	return 0;
}

static const struct thermal_zone_device_ops ops = { .get_temp = temperature };

static int add_zones(void)
{
	int i;

	for (i = 0; i < SENSORS; i++) {
		struct thermal_zone_device *tz;
		char name[20];

		snprintf(name, sizeof(name), "y2q-tsens0-%02u", i + 1);
		tz = thermal_tripless_zone_device_register(name, &sample[i], &ops, NULL);
		if (IS_ERR(tz) || thermal_zone_device_enable(tz))
			return -ENODEV;
	}
	return 0;
}

#if !MODEL
static void __iomem *tm;
#endif
static int sweep(bool first)
{
	int i, peak = 0, values[SENSORS];
	u32 word;
#if MODEL
	unsigned long sec = ktime_get_seconds();

	if (sec >= 8 && fault("lab,stale"))
		msleep(5000);
#else
	/* TM only. Reject a TSENS watchdog or cycle-monitor fault. */
	if (readl(tm + 0x14) & GENMASK(31, 30))
		return -EIO;
#endif
	for (i = 0; i < SENSORS; i++) {
#if MODEL
		word = BIT(21) | 380;
		if (i == 13) {
			if (fault("lab,entry")) word = BIT(21) | 450;
			if (sec >= 6 && fault("lab,hot")) word = BIT(21) | (sec >= 8 ? 700 : 600);
			if (sec >= 8 && fault("lab,missing")) word = 0;
			if (sec >= 8 && fault("lab,invalid")) word = BIT(21);
		}
#else
		if (readl_poll_timeout(tm + 0xa0 + 4 * (i + 1), word,
				       word & BIT(21), 50, 20000))
			return -ETIMEDOUT;
#endif
		values[i] = sign_extend32(word, 11) * 100;
		if (!(word & BIT(21)) || (word & (BIT(20) | BIT(19) | BIT(16))) ||
		    values[i] < 5000 || values[i] > 120000)
			return -ERANGE;
		peak = max(peak, values[i]);
	}
	if (peak >= 70000 || (first && peak >= 45000)) {
		pr_warn("Y2Q_BASE thermal warning peak_mC=%d\n", peak);
		return -EOVERFLOW;
	}
	if (peak >= 60000)
		pr_warn_ratelimited("Y2Q_BASE thermal warning peak_mC=%d\n", peak);
	if (!first && !fresh())
		return -ETIME;
	for (i = 0; i < SENSORS; i++)
		WRITE_ONCE(sample[i], values[i]);
	smp_store_release(&last_good, jiffies);
	return 0;
}

static int monitor(void *unused)
{
	int ret;
#if !MODEL
	struct device_node *np;
#endif
	wait_for_completion(&armed);
	pr_info("Y2Q_BASE thermal start\n");
#if !MODEL
	np = of_find_node_by_path("/soc@0/thermal-sensor@c263000");
	if (np && of_device_is_compatible(np, "qcom,sm8250-tsens") &&
	    of_device_is_available(np))
		tm = of_iomap(np, 0);
	of_node_put(np);
	if (!tm)
		goto fail;
#endif
	ret = sweep(true);
	if (ret || add_zones() || !fresh())
		goto fail;
	pr_info("Y2Q_BASE thermal zones=%d\n", SENSORS);
#if MODEL
	if (fault("lab,pet-stop"))
		kthread_run(pet_test, NULL, "y2q-pet");
#endif
	if (IS_ERR(kthread_run(probe_epss, NULL, "y2q-epss")))
		pr_warn("Y2Q_BASE cpufreq unavailable\n");
	if (IS_ERR(kthread_run(test_heap, NULL, "y2q-heap")))
		pr_warn("Y2Q_BASE heap retained\n");
	do {
		msleep(200);
		ret = sweep(false);
	} while (!ret);
fail:
	WRITE_ONCE(stopped, true);
	pr_err("Y2Q_BASE thermal stop\n");
	return 0;
}

static int __init y2q_base_init(void)
{
	if (!of_machine_is_compatible("samsung,y2q") ||
	    !of_machine_is_compatible(MODEL ? "lab,y2q-download" : "qcom,sm8250"))
		return -ENODEV;
	if (IS_ERR(kthread_run(monitor, NULL, "y2q-tsens")))
		return -ENOMEM;
	return sysfs_create_file(kernel_kobj, &health_attr.attr);
}
late_initcall(y2q_base_init);

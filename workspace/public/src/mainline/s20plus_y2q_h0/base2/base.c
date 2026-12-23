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
static bool stopped, overheated;
static unsigned int history;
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
	/* The sampler can stall. Only a completed sweep advances last_good. */
	{
		unsigned long last = smp_load_acquire(&last_good);
		char why = '0';

#if MODEL
		if (fault("lab,health-lost") && ktime_get_seconds() >= 8)
			return -EIO;
#endif
		if (READ_ONCE(overheated))
			why = 'H';
		else if (ktime_get_seconds() >= 20 &&
			 (!last || time_after_eq(jiffies, last + 5 * HZ)))
			why = last ? 'L' : 'N';
		if (why != '0')
			WRITE_ONCE(stopped, true);
#if MODEL
		if (fault("lab,pet-stop") && ktime_get_seconds() < 6 && fresh())
			WRITE_ONCE(last_pet, jiffies);
#endif
		return sysfs_emit(buf, "%c%02x\n", why, READ_ONCE(history));
	}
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
/* Auxiliary work cannot stall sampling. Zone export is optional. */
static int auxiliary(void *unused)
{
	if (IS_ERR(kthread_run(probe_epss, NULL, "y2q-epss")))
		pr_warn("Y2Q_BASE cpufreq unavailable\n");
	if (IS_ERR(kthread_run(test_heap, NULL, "y2q-heap")))
		pr_warn("Y2Q_BASE heap retained\n");
	if (
#if MODEL
	    fault("lab,zones-fail") ||
#endif
	    add_zones())
		pr_warn("Y2Q_BASE zones unavailable\n");
	else
		pr_info("Y2Q_BASE thermal zones=%d\n", SENSORS);
	return 0;
}

#if MODEL
static u32 test_word(int i, unsigned long sec, bool first)
{
	u32 word = BIT(21) | 380;

	if (i != SENSORS - 1)
		return word;
	if (fault("lab,entry") && sec < 10)
		return BIT(21) | 699;
	if (fault("lab,flags"))
		return word | GENMASK(20, 16);
	if ((fault("lab,late-valid") && sec < 10) || fault("lab,never"))
		return 0;
	if (fault("lab,hot") && sec >= 6)
		return BIT(21) | (sec >= 8 ? 700 : 600);
	if (fault("lab,boot-hot"))
		return BIT(21) | 700;
	if (fault("lab,blip") && first)
		return BIT(21) | 700;
	if ((fault("lab,missing") && sec >= 8) ||
	    (fault("lab,gap") && sec >= 22 && sec < 25))
		return 0;
	if (fault("lab,invalid") && sec >= 8)
		return BIT(21);
	return word;
}
#endif

static int monitor(void *unused)
{
	unsigned int previous = ~0U, hot = 0;
	bool launched = false;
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
	if (!tm) {
		pr_warn("Y2Q_BASE TM unavailable\n");
		return 0;
	}
#else
	if (fault("lab,pet-stop"))
		kthread_run(pet_test, NULL, "y2q-pet");
#endif
	for (;;) {
		u32 raw[SENSORS], status, ready, flags = 0, invalid = 0;
		int i, peak = 0, values[SENSORS];
		unsigned long sec = ktime_get_seconds();
#if MODEL
		if (sec >= 22 && fault("lab,stale"))
			msleep(10000);
		status = fault("lab,sticky") ? GENMASK(31, 30) : 0;
		ready = 9;
#else
		status = readl(tm + 0x14);
		ready = readl(tm + 0xe4);
#endif
		if (status & GENMASK(31, 30))
			flags |= BIT(0);
		for (i = 0; i < SENSORS; i++) {
#if MODEL
			raw[i] = test_word(i, sec, previous == ~0U);
#else
			raw[i] = readl(tm + 0xa0 + 4 * (i + 1));
#endif
			if (raw[i] & GENMASK(20, 16))
				flags |= BIT(2);
			values[i] = sign_extend32(raw[i], 11) * 100;
			if (!(raw[i] & BIT(21)) || values[i] < 5000 || values[i] > 120000) {
				invalid |= BIT(i);
				continue;
			}
			peak = max(peak, values[i]);
		}
		if (peak >= 45000)
			flags |= BIT(1);
		if (invalid)
			flags |= BIT(3);
		if (peak >= 70000)
			flags |= BIT(4);
		WRITE_ONCE(history, READ_ONCE(history) | flags);
		if (previous != flags || (sec < 20 && flags && !(sec % 5))) {
			pr_info("Y2Q_BASE TSENS status=%08x trdy=%08x peak_mC=%d invalid=%04x flags=%02x\n",
				status, ready, peak, invalid, flags);
			if (previous == ~0U)
				pr_info("Y2Q_BASE TSENS first=%*phN\n", (int)sizeof(raw), raw);
			previous = flags;
		}
		/* Never discard a valid high reading because another channel is absent. */
		hot = peak >= 70000 ? hot + 1 : 0;
		if (hot == 2) {
			WRITE_ONCE(stopped, true);
			WRITE_ONCE(overheated, true);
			pr_err("Y2Q_BASE confirmed hot peak_mC=%d\n", peak);
			return 0;
		}
		if (!invalid) {
			for (i = 0; i < SENSORS; i++)
				WRITE_ONCE(sample[i], values[i]);
			smp_store_release(&last_good, jiffies);
			if (!launched && !hot && !READ_ONCE(stopped)) {
				launched = true;
				if (IS_ERR(kthread_run(auxiliary, NULL, "y2q-aux")))
					pr_warn("Y2Q_BASE auxiliary unavailable\n");
			}
		}
		msleep(200);
	}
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

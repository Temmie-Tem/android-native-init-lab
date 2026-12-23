// SPDX-License-Identifier: GPL-2.0
#include "charge.h"

/* Only the test kernel has a panel-off witness. No DT flag is accepted
 * as evidence on a phone. The compile-time cap alone never extends a stay. */
static bool panel_dark(void)
{
#if MODEL
	return fault("lab,dark");
#else
	return false;
#endif
}

static unsigned long last_pulse;
static atomic_t started_power = ATOMIC_INIT(0);

static bool extendable(void)
{
	unsigned long last = READ_ONCE(battery_good);

	return STAY_MINUTES == 60 && panel_dark() && cpu_safe() && !READ_ONCE(cooling) &&
		last && time_before(jiffies, last + 2 * HZ) && !READ_ONCE(danger) &&
		!atomic_read(&closing) && !smp_load_acquire(&power_done);
}

static bool beat(const char *buf, size_t count)
{
	if (count != 5 || memcmp(buf, "beat\n", 5) || !extendable() ||
	    ktime_get_seconds() >= 3552)
		return false;
	WRITE_ONCE(last_pulse, jiffies);
	return true;
}

static ssize_t pulse_store(struct kobject *k, struct kobj_attribute *a, const char *buf, size_t count)
{
	if (!uid_eq(current_euid(), KUIDT_INIT(1000)) || !beat(buf, count))
		return -EPERM;
	return count;
}

static bool extended(void)
{
	unsigned long last;

#if MODEL
	/* Clocked input fixture. Submit the same fixed payload through the parser. */
	if (ktime_get_seconds() % 10 == 0 &&
	    (fault("lab,steady") || (fault("lab,expire") && ktime_get_seconds() <= 550)))
		beat("beat\n", 5);
#endif
	last = READ_ONCE(last_pulse);
	return last && time_before(jiffies, last + 30 * HZ) && extendable();
}

static ssize_t control_store(struct kobject *k, struct kobj_attribute *a,
			     const char *buf, size_t count)
{
	int end;

	if (task_tgid_nr(current) != 1)
		return -EPERM;
	if (count == 5 && !memcmp(buf, "muxok", 5)) {
		if (atomic_read(&closing) || atomic_cmpxchg(&started_power, 0, 1))
			return -EBUSY;
		if (IS_ERR(kthread_run(charger_thread, NULL, "y2q-power"))) {
			smp_store_release(&power_done, true);
			return -ENOMEM;
		}
		return count;
	}
	if (count == 4 && !memcmp(buf, "stop", 4))
		end = SAFE_OFF;
	else if (count == 4 && !memcmp(buf, "exit", 4))
		end = RESTORE;
	else
		return -EINVAL;
	WRITE_ONCE(close_deadline, ktime_get_ns() + 250 * NSEC_PER_MSEC);
	if (atomic_cmpxchg(&closing, RUNNING, end))
		return -EBUSY;
	wake_up(&power_wait);
	return count;
}

static ssize_t control_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	return sysfs_emit(buf, "%u\n", !atomic_read(&started_power) || smp_load_acquire(&power_done));
}

static struct kobj_attribute control = __ATTR(y2q_power, 0600, control_show, control_store);
static struct kobj_attribute pulse = __ATTR(y2q_pulse, 0200, NULL, pulse_store);

static void __init setup_power(void)
{
	if (sysfs_create_file(kernel_kobj, &control.attr))
		pr_warn("Y2Q_POWER unavailable\n");
	if (sysfs_create_file(kernel_kobj, &pulse.attr) ||
	    sysfs_file_change_owner(kernel_kobj, "y2q_pulse", KUIDT_INIT(1000), KGIDT_INIT(1000)))
		pr_warn("Y2Q_PULSE unavailable\n");
}

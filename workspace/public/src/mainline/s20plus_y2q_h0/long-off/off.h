// SPDX-License-Identifier: GPL-2.0
#include "bus.h"

/* C = Samsung SM-G986N drivers/battery_v2/max77705_charger.c.
 * Target    Old       New       Stock lines             Readback
 * MAX 69:B7 05 or 15  04 or 14  C1605-09,1716-18       entire B7
 * MAX 69:BD open      no write  C89-101                 unchanged BD
 *
 * Only caller is the once-only worker holding the SE0 segment. No writes
 * in the sampling loop, sysfs show, guardian, or shutdown path.
 */
static const char *off_once(const struct snapshot *first, u64 deadline)
{
	struct snapshot check;
	u8 msg[] = { 0xb7, first->mode & ~1 };
	u8 mode, protect;
	bool ack;

	if (!acceptable(first) || !snapshot(&check) || !acceptable(&check) ||
	    memcmp(first, &check, sizeof(check)))
		return "refused";
	if (!(check.mode & 1))
		return "already_off";
	if ((check.mode != 0x05 && check.mode != 0x15) || ktime_get_ns() >= deadline)
		return "refused";
#if MODEL
	ack = model_mode_write(msg);
#else
	{
		struct i2c_msg m = { .addr = 0x69, .len = sizeof(msg), .buf = msg };

		if (bus->retries)
			return "refused";
		ack = __i2c_transfer(bus, &m, 1) == 1;
	}
#endif
	if (!byte_in(0x69, 0xb7, &mode) || !byte_in(0x69, 0xbd, &protect) ||
	    !ack || mode != msg[1] || protect != check.protect)
		return "unverified";
	return "off_verified";
}

/* Gauge reads are observation only. A failed row invalidates the cached
 * measurements. Polling sysfs never does I/O or waits for the bus. */
struct observation {
	u16 status, soc, cell, amps, temp;
	u8 mode, detail, protect;
	bool charger_ok, gauge_ok;
	unsigned int seq;
	u64 sec;
};
static DEFINE_SPINLOCK(cache_lock);
static struct observation cache;
static int inherited = -1;
static const char *outcome = "not_started";

static void observe(unsigned int seq)
{
	struct observation row = { .seq = seq };
	struct snapshot s;
	bool log = seq == 1 || !(seq % 30);

	if (lock_bus()) {
		row.charger_ok = snapshot(&s);
		if (row.charger_ok) {
			row.mode = s.mode;
			row.detail = s.detail;
			row.protect = s.protect;
			row.gauge_ok = gauge_word(0, &row.status) && gauge_word(6, &row.soc) &&
				gauge_word(9, &row.cell) && gauge_word(10, &row.amps) &&
				gauge_word(8, &row.temp);
		}
		unlock_bus();
	}
	row.sec = ktime_get_seconds();
	spin_lock(&cache_lock);
	log |= cache.charger_ok != row.charger_ok || cache.gauge_ok != row.gauge_ok ||
		cache.mode != row.mode || cache.detail != row.detail;
	cache = row;
	spin_unlock(&cache_lock);
	if (log)
		pr_info("Y2Q_OFF sample=%u charger_read=%u mode=%02x detail=%02x gauge_read=%u status=%04x soc256=%u uv=%u ua=%d cached_mC=%d\n",
			row.seq, row.charger_ok, row.mode, row.detail, row.gauge_ok, row.status,
			row.soc, row.cell * 625 / 8, (s16)row.amps * 625 / 2,
			(s16)row.temp * 1000 / 256);
}

static int charger_thread(void *unused)
{
	struct snapshot first;
	const char *result;
	u64 deadline;
	unsigned int i;

	pr_info("Y2Q_OFF start after mux\n");
	if (!acquire_se0() || !lock_bus())
		goto refused;
	deadline = ktime_get_ns() + 100 * NSEC_PER_MSEC;
	if (!snapshot(&first)) {
		unlock_bus();
		goto refused;
	}
	WRITE_ONCE(inherited, first.mode);
	pr_info("Y2Q_OFF inherited mode=%02x protect=%02x detail=%02x ok=%02x input=%02x cv=%02x path=%02x limit=%02x\n",
		first.mode, first.protect, first.detail, first.ok, first.input,
		first.cv, first.path, first.limit);
	result = off_once(&first, deadline);
	unlock_bus();
	WRITE_ONCE(outcome, result);
	pr_info("Y2Q_OFF result=%s\n", result);
	for (i = 1; ; i++) {
		observe(i);
		msleep(1000);
	}
refused:
	WRITE_ONCE(outcome, "refused");
	pr_warn("Y2Q_OFF result=refused bus or identity\n");
	release_bus();
	return 0;
}

static ssize_t control_store(struct kobject *k, struct kobj_attribute *a,
			     const char *buf, size_t count)
{
	static atomic_t started = ATOMIC_INIT(0);

	if (task_tgid_nr(current) != 1 || count != 5 || memcmp(buf, "muxok", 5))
		return -EPERM;
	if (atomic_cmpxchg(&started, 0, 1))
		return -EBUSY;
	WRITE_ONCE(outcome, "started");
	if (IS_ERR(kthread_run(charger_thread, NULL, "y2q-off"))) {
		WRITE_ONCE(outcome, "unavailable");
		return -ENOMEM;
	}
	return count;
}

static ssize_t status_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	struct observation r;
	int n;

	spin_lock(&cache_lock);
	r = cache;
	spin_unlock(&cache_lock);
	n = sysfs_emit(buf, "off_attempt=%s inherited_mode=%d sample=%u sampled_s=%llu now_s=%llu charger_read=%u",
		READ_ONCE(outcome), READ_ONCE(inherited), r.seq, r.sec, ktime_get_seconds(), r.charger_ok);
	if (r.charger_ok)
		n += sysfs_emit_at(buf, n, " mode=%u charging_enabled=%u detail=%02x protect=%02x",
			r.mode, r.mode & 1, r.detail, r.protect);
	n += sysfs_emit_at(buf, n, "\ngauge_read=%u", r.gauge_ok);
	if (r.gauge_ok)
		n += sysfs_emit_at(buf, n, " status=%04x soc256=%u uv=%u ua=%d cached_mC=%d",
			r.status, r.soc, r.cell * 625 / 8, (s16)r.amps * 625 / 2,
			(s16)r.temp * 1000 / 256);
	n += sysfs_emit_at(buf, n, "\ncooling_level=%u\n", READ_ONCE(cooling));
	return n + bandwidth_show(buf, n);
}

static struct kobj_attribute control = __ATTR(y2q_power, 0200, NULL, control_store);
static struct kobj_attribute status_attr = __ATTR(y2q_status, 0444, status_show, NULL);

static void __init setup_power(void)
{
	if (sysfs_create_file(kernel_kobj, &status_attr.attr))
		pr_warn("Y2Q_OFF status unavailable\n");
	if (sysfs_create_file(kernel_kobj, &control.attr))
		pr_warn("Y2Q_OFF unavailable\n");
}

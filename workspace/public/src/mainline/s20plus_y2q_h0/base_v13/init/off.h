// SPDX-License-Identifier: GPL-2.0
#include "bus.h"
#include "admission.h"

/* One writer. ACM sees a coherent cached pair and never waits for I2C. */
static DEFINE_SPINLOCK(cache_lock);
static char raw[] = "b7=--/-- bd=--/--";
static bool danger;

static void publish_bytes(const struct snapshot *first, int mode, int protect,
			  const char *reason, int ack)
{
	char b7[3] = "--", bd[3] = "--";

	if (mode >= 0)
		snprintf(b7, sizeof(b7), "%02x", mode);
	if (protect >= 0)
		snprintf(bd, sizeof(bd), "%02x", protect);
	spin_lock(&cache_lock);
	snprintf(raw, sizeof(raw), "b7=%02x/%s bd=%02x/%s", first->mode, b7, first->protect, bd);
	spin_unlock(&cache_lock);
	if (reason) {
		pr_err("Y2Q_OFF danger reason=%s ack=%d %s\n", reason, ack, raw);
		smp_store_release(&danger, true);
	}
}

static ssize_t control_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	int n;

	spin_lock(&cache_lock);
	n = sysfs_emit(buf, "%s\n", raw);
	spin_unlock(&cache_lock);
	return n;
}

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
	bool ack, have_mode, have_protect;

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

		if (!fresh() || bus->retries)
			return "refused";
		ack = __i2c_transfer(bus, &m, 1) == 1;
	}
#endif
	have_mode = byte_in(0x69, 0xb7, &mode);
	have_protect = have_mode && byte_in(0x69, 0xbd, &protect);
	if (!have_protect || !ack || mode != msg[1] || protect != check.protect) {
		publish_bytes(first, have_mode ? mode : -1, have_protect ? protect : -1,
			      "unverified", ack);
		return "unverified";
	}
	publish_bytes(first, mode, protect, NULL, ack);
	return "off_verified";
}

/* Gauge reads are observation only. A failed row invalidates the cached
 * measurements. Polling sysfs never does I/O or waits for the bus. */
struct observation {
	u16 status, soc, cell, amps, temp, iin;
	bool input_ok;
	u8 mode, detail, protect;
	bool charger_ok, gauge_ok;
	unsigned int seq;
	u64 sec;
};
static struct observation cache;
static unsigned long gauge_valid;
static const char *gauge_error = "stale";

static const char *power_block(void)
{
	unsigned long valid = smp_load_acquire(&gauge_valid);

	if (!valid)
		return READ_ONCE(gauge_error);
	return time_before(jiffies, valid + 2*HZ) ? NULL : "stale";
}

static void power_invalid(const char *reason)
{
	WRITE_ONCE(gauge_error, reason);
	smp_store_release(&gauge_valid, 0);
}

static int inherited = -1;
static const char *outcome = "not_started";

static unsigned int observe(unsigned int seq, const struct snapshot *first, int expected)
{
	unsigned long started = jiffies;
	struct observation row = { .seq = seq };
	struct snapshot s;
	const char *reason = "charger-read";
	unsigned int interval = 1000;
	bool log = seq == 1 || !(seq % 30);

	if (lock_bus()) {
		row.charger_ok = snapshot(&s);
		if (row.charger_ok) {
			if (expected >= 0 && s.mode != expected) {
				unlock_bus();
				publish_bytes(first, s.mode, s.protect, "changed", 1);
				power_invalid("mode");
				return 0;
			}
			publish_bytes(first, s.mode, s.protect, NULL, 0);
			row.mode = s.mode;
			row.detail = s.detail;
			row.protect = s.protect;
			row.gauge_ok = gauge_word(0, &row.status) && gauge_word(6, &row.soc) &&
				gauge_word(9, &row.cell);
			reason = power_fault(true, acceptable(&s), expected, s.mode, row.gauge_ok,
					     row.status, row.soc, row.cell);
			row.gauge_ok = row.gauge_ok && gauge_word(10, &row.amps) &&
				gauge_word(8, &row.temp);
			row.input_ok = row.gauge_ok && gauge_word(0xd0, &row.iin) && !(row.iin & BIT(15));
		}
		unlock_bus();
	}
	row.sec = ktime_get_seconds();
	spin_lock(&cache_lock);
	log |= cache.charger_ok != row.charger_ok || cache.gauge_ok != row.gauge_ok ||
		cache.mode != row.mode || cache.detail != row.detail;
	cache = row;
	if (reason)
		power_invalid(reason);
	else if (row.gauge_ok)
		smp_store_release(&gauge_valid, started);
	else if (!power_block())
		/* Only current or cached TEMP was missing. Keep the previous
		 * deadline and bring the next read forward. No write retry. */
		interval = 500;
	else
		power_invalid("telemetry-read");
	spin_unlock(&cache_lock);
	if (log)
		pr_info("Y2Q_OFF sample=%u charger_read=%u mode=%02x detail=%02x gauge_read=%u status=%04x soc256=%u uv=%u ua=%d cached_mC=%d\n",
			row.seq, row.charger_ok, row.mode, row.detail, row.gauge_ok, row.status,
			row.soc, row.cell * 625 / 8, (s16)row.amps * 625 / 2,
			(s16)row.temp * 1000 / 256);
	return interval;
}

static int charger_thread(void *unused)
{
	struct snapshot first;
	const char *result;
	int expected;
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
	publish_bytes(&first, -1, -1, NULL, 0);
	pr_info("Y2Q_OFF inherited mode=%02x protect=%02x detail=%02x ok=%02x input=%02x cv=%02x path=%02x limit=%02x\n",
		first.mode, first.protect, first.detail, first.ok, first.input,
		first.cv, first.path, first.limit);
	result = off_once(&first, deadline);
	unlock_bus();
	WRITE_ONCE(outcome, result);
	pr_info("Y2Q_OFF result=%s\n", result);
	if (!strcmp(result, "unverified")) {
		power_invalid("mode-unverified");
		goto done;
	}
	expected = !strcmp(result, "off_verified") ? first.mode & ~1 : !strcmp(result, "already_off") ? first.mode : -1;
	for (i = 1; !READ_ONCE(stopped); i++) {
		unsigned int interval = observe(i, &first, expected);

		if (!interval)
			break;
		msleep(interval);
	}
	goto done;
refused:
	power_invalid("charger-read");
	WRITE_ONCE(outcome, "refused");
	pr_warn("Y2Q_OFF result=refused bus or identity\n");
done:
	release_bus();
	return 0;
}

static ssize_t control_store(struct kobject *k, struct kobj_attribute *a,
			     const char *buf, size_t count)
{
	static atomic_t started = ATOMIC_INIT(0);

	if (!completion_done(&services) || !fresh() || task_tgid_nr(current) != 1 || count != 5 || memcmp(buf, "muxok", 5))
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
	if (r.input_ok)
		n += sysfs_emit_at(buf, n, " input_uA=%u", r.iin * 125);
	else
		n += sysfs_emit_at(buf, n, " input_uA=unknown");
	n += sysfs_emit_at(buf, n, " power_block=%s", power_block() ?: "none");
	n += sysfs_emit_at(buf, n, "\ncooling_level=%u\n", READ_ONCE(cooling));
	return n + bandwidth_show(buf, n);
}

static struct kobj_attribute control = __ATTR(y2q_power, 0600, control_show, control_store);
static struct kobj_attribute status_attr = __ATTR(y2q_status, 0444, status_show, NULL);

static void __init setup_power(void)
{
	if (sysfs_create_file(kernel_kobj, &status_attr.attr))
		pr_warn("Y2Q_OFF status unavailable\n");
	if (sysfs_create_file(kernel_kobj, &control.attr))
		pr_warn("Y2Q_OFF unavailable\n");
}

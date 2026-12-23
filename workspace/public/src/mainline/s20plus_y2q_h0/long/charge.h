// SPDX-License-Identifier: GPL-2.0
#include <linux/wait.h>
enum { RUNNING, RESTORE, SAFE_OFF };
static atomic_t closing = ATOMIC_INIT(RUNNING);
#include "bus.h"
static DECLARE_WAIT_QUEUE_HEAD(power_wait);
static bool power_done, danger;
static unsigned long battery_good, last_charge_check;
static bool possibly_on;
static u64 close_deadline;

/* Admission failure is local. A controller-owned on vote without supervision
 * is different, including a hung transaction and an uncertain write. */
static bool power_hazard(void)
{
	if (smp_load_acquire(&possibly_on) &&
	    time_after_eq(jiffies, READ_ONCE(last_charge_check) + 3 * HZ))
		WRITE_ONCE(danger, true);
	return READ_ONCE(danger);
}
static unsigned long last_control;

static bool cpu_safe(void)
{
	int i;

	if (!fresh())
		return false;
	for (i = 0; i < SENSORS; i++)
		if (READ_ONCE(sample[i]) >= 70000)
			return false;
	return true;
}

static bool permit_on(int expected)
{
	return cpu_safe() && !READ_ONCE(danger) &&
		time_before(jiffies, READ_ONCE(last_control) + HZ) &&
		atomic_read(&closing) == expected && expected != SAFE_OFF &&
		(expected == RUNNING || ktime_get_ns() < READ_ONCE(close_deadline));
}
#include "writes.h"

/* Exact Samsung ADC table, in uV at 90 down to -20 C in 5 C steps. */
static int to_mc(int uv)
{
	static const int table[] = {
		138199,161533,186995,214402,249134,288847,341868,396892,
		460726,535005,615065,704397,800865,899552,1008268,1121431,
		1232583,1338104,1426520,1514907,1587874,1647527,1699531
	};
	int i;

	if (uv < table[0])
		return INT_MIN;
	for (i = 1; i < ARRAY_SIZE(table); i++)
		if (uv <= table[i])
			return 90000 - 5000 * (i - 1) -
				5000 * (uv - table[i-1]) / (table[i] - table[i-1]);
	return INT_MIN;
}

static int convert(void)
{
	u8 cfg[5], s, raw[2];
	bool busy = false;
	int i;

	if (!adc_read5(8, &s, 1) || s & 0x82 || !adc_read5(0x42, cfg, 5) ||
	    !start_conversion(cfg))
		return -1;
	for (i = 0; i < 20; i++) {
		if (!adc_read5(8, &s, 1) || (s & 0x80))
			return -1;
		if (s & 2)
			busy = true;
		if ((s & 3) == 1) {
			if (!busy || !adc_read5(0x42, cfg, 5) || cfg[2] != 0x52 ||
			    !adc_read5(0x50, raw, 2))
				return -1;
			return div_u64((u64)get_unaligned_le16(raw) * 1875000, 0x70e4);
		}
		usleep_range(100, 180);
	}
	return -1;
}

static int battery_temp(void)
{
	int i, total = 0, low = INT_MAX, high = 0;

	for (i = 0; i < 5; i++) {
		int uv = convert();
		int t = to_mc(uv);

		if (t == INT_MIN || t > 40000 || t < 10000)
			return t; /* never discard a hot sample as an outlier */
		total += uv;
		low = min(low, uv);
		high = max(high, uv);
	}
	if (high - low > 50000)
		return INT_MIN;
	return to_mc((total - low - high) / 3);
}

struct power_state {
	u8 entry, expected;
	bool adc_ok;
	unsigned int positive, negative, cycles;
};

/* A healthy normal exit restores the exact entry mode, including the WDT bit.
 * Safety shutdown and unavailable observations never authorize re-enabling. */
static int decide(int close, bool entry, bool on, u16 soc, int uv, int mc)
{
	if (close == SAFE_OFF || mc < 10000 || mc > 40000 || !soc || soc > 25600 ||
	    uv < 3100000 || uv >= 4350000)
		return 0;
	if (close == RESTORE)
		return entry;
	if (soc >= 80 * 256 || uv >= 4150000)
		return 0;
	if (soc <= 60 * 256)
		return 1;
	return on;
}

static bool sample_power(struct power_state *p, int close)
{
	struct snapshot s;
	u16 status = 0, soc = 0, cell = 0, amps = 0;
	int uv, ua, mc;
	bool ok, valid, on, want, changed;
	u64 off_until, until = ktime_get_ns() + 350 * NSEC_PER_MSEC;

#if MODEL
	model_next();
#endif
	mc = p->adc_ok ? battery_temp() : INT_MIN;
	if (mc > 40000)
		WRITE_ONCE(danger, true);
	if (!lock_bus())
		return false;
	/* A failed ADC request cannot burn the protective off window.
	 * Both snapshots and the one off attempt must still fit 100 ms. */
	off_until = ktime_get_ns() + 100 * NSEC_PER_MSEC;
	ok = snapshot(&s) && acceptable(&s) && s.mode == p->expected;
	if (!ok)
		goto out;
	valid = gauge_word(0, &status) && !(status & 10) && gauge_word(6, &soc) &&
		gauge_word(9, &cell) && gauge_word(10, &amps);
	uv = cell * 625 / 8;
	ua = (s16)amps * 625 / 2;
	valid = valid && soc && soc <= 25600 && uv >= 3100000 && uv < 4350000 &&
		mc >= 10000 && mc <= 40000 && abs(ua) <= 6000000 &&
		ktime_get_ns() < until && permit_on(close);
	on = s.mode & 1;
	p->positive = !on && valid && ua > 30000 ? p->positive + 1 : 0;
	p->negative = !on && valid && ua < -300000 ? p->negative + 1 : 0;
	if (p->positive >= 3)
		WRITE_ONCE(danger, true);
	if (p->positive >= 3 || p->negative >= 3)
		valid = false;
	want = valid && decide(close, p->entry & 1, on, soc, uv, mc);
	changed = on != want;
	if (changed) {
		if (want && atomic_read(&closing) != close) {
			ok = false;
			goto out;
		}
		ok = switch_bit(&s, want, close, want ? min(until, off_until) : off_until);
		if (ok) {
			p->expected ^= 1;
			smp_store_release(&possibly_on, want);
		}
	}
	if (!valid || changed || close || p->cycles % 30 == 0)
		pr_info("Y2Q_POWER row=%u valid=%u uv=%d ua=%d soc256=%u mc=%d on=%u want=%u verified=%u close=%d\n",
			p->cycles, valid, uv, ua, soc, mc, on, want, ok, close);
	p->cycles++;
	if (!valid || !ok || (close && p->entry != p->expected))
		ok = false;
out:
	unlock_bus();
	return ok;
}

#if MODEL
#include "boundaries.h"
#endif
static int charger_thread(void *unused)
{
	struct power_state p = {};
	struct snapshot s;
	bool ok;
	int end;

	pr_info("Y2Q_POWER start after mux\n");
	if (!acquire_se0() || !lock_bus())
		goto done;
	ok = snapshot(&s) && acceptable(&s);
	unlock_bus();
	if (!ok)
		goto done;
#if MODEL
	if (fault("lab,boundaries") && !exercise_limits(s))
		pr_err("Y2Q_SIM boundaries failed\n");
#endif
	p.entry = p.expected = s.mode;
	p.adc_ok = acquire_adc();
	for (;;) {
		end = atomic_read(&closing);
		if (!sample_power(&p, end)) {
			if (smp_load_acquire(&possibly_on)) {
				pr_err("Y2Q_POWER unverified on ownership\n");
				WRITE_ONCE(danger, true);
			}
			break;
		}
		WRITE_ONCE(last_charge_check, jiffies);
		if (end) {
			pr_info("Y2Q_POWER exit matched entry\n");
			smp_store_release(&power_done, true);
			/* Failed reset: never leave a confirmed restored on state
			 * running indefinitely after supervision has ended. */
			if (p.expected & 1) {
				msleep(1000);
				pr_warn("Y2Q_POWER still running, requesting safe off\n");
				sample_power(&p, SAFE_OFF);
			}
			break;
		}
		WRITE_ONCE(battery_good, jiffies);
		wait_event_timeout(power_wait, atomic_read(&closing) != RUNNING, HZ);
	}
done:
	WRITE_ONCE(battery_good, 0);
	release_bus();
	pr_info("Y2Q_POWER stopped cycles=%u\n", p.cycles);
	smp_store_release(&power_done, true);
	return 0;
}

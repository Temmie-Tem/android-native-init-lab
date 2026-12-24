// SPDX-License-Identifier: GPL-2.0-only
/* Private root-only experiment. Nothing in the guardian, panel, radio
 * teardown or sensor paths waits for this lock or performs a transition. */
extern atomic_t y2q_bcm_errors;
enum { REF, WIFI, FABRIC, XO, CPU1 };
static DEFINE_MUTEX(probe_lock);
static int active_test, last_phase, saved_pm = -1, observed_pm = -1;
static bool xo_owned;

#if MODEL
static int fake_pm = 2, fake_cpu;
static unsigned long idle_start;
static u64 sim_ns;
static bool sim_clock = true;
static int y2q_station_pm(int op)
{
	if (op < 0)
		return fake_pm;
	if (!fault("lab,power-miss"))
		fake_pm = op;
	return 0;
}

static int y2q_idle1(int change, u64 *calls, u64 *usec)
{
	if (fake_cpu) {
		sim_ns += jiffies_to_nsecs(jiffies - idle_start);
		idle_start = jiffies;
	}
	if (change >= 0) {
		fake_cpu = change;
		idle_start = jiffies;
	}
	*usec = div_u64(sim_ns, 1000);
	*calls = div_u64(*usec, 10000);
	return fake_cpu;
}
#else
extern int y2q_station_pm(int set);
extern int y2q_idle1(int change, u64 *calls, u64 *usec);
#endif

static int measured_xo(void)
{
#if MODEL
	return sim_clock;
#else
	u32 v;
	if (!added_xo || !gcc_regs)
		return -ENODEV;
	if (regmap_read(gcc_regs, 0xb044, &v))
		return -EIO;
	if ((v & (BIT(31) | 1)) == 1)
		return 1;
	return (v & (BIT(31) | 1)) == BIT(31) ? 0 : -EAGAIN;
#endif
}

static int switch_xo(bool release)
{
	int rc = 0;

	/* Only our own extra reference to a previously halted GCC branch,
	 * after the one completed DSI transaction and manual confirmation.
	 * No rate, PLL, parent, HF or performance state operation. */
	if (release) {
		if (!smp_load_acquire(&dark) || !sent || !clocks_held ||
		    !dpu_quiet || !dsi_complete || measured_xo() != 1)
			return -ENODEV;
		xo_owned = true;
	} else if (!xo_owned) {
		return 0;
	}
#if MODEL
	sim_clock = !release;
#else
	if (release)
		clk_disable_unprepare(added_xo);
	else
		rc = clk_prepare_enable(added_xo);
#endif
	return rc ?: (measured_xo() == !release ? 0 : -EIO);
}

static int power_action(int test, bool start)
{
	u64 calls, usec;
	int val, rc, goal;

	switch (test) {
	case WIFI:
		if (start) {
			val = y2q_station_pm(-1);
			observed_pm = val;
			if (val != 0 && val != 2)
				return -EOPNOTSUPP;
			saved_pm = val;
		} else if (saved_pm < 0) {
			return 0;
		}
		goal = start ? 2 - saved_pm : saved_pm;
		rc = y2q_station_pm(goal);
		observed_pm = y2q_station_pm(-1);
		return rc ?: (observed_pm == goal ? 0 : -EIO);
	case FABRIC:
		if (start && !smp_load_acquire(&bandwidth_ready))
			return -ENODEV;
		WRITE_ONCE(trim, start);
		return 0;
	case XO:
		return switch_xo(start);
	case CPU1:
		val = y2q_idle1(start, &calls, &usec);
		return val == start ? 0 : val < 0 ? val : -EIO;
	default:
		return -EINVAL;
	}
}

static ssize_t probe_store(struct kobject *k, struct kobj_attribute *a,
			   const char *buf, size_t n)
{
	unsigned int phase, sec = ktime_get_seconds();
	int target, rc = -EPERM;

	if (!mutex_trylock(&probe_lock))
		return -EBUSY;
	if (READ_ONCE(stopped) || sec < 552 || sec >= 1790)
		goto out;
	if (sysfs_streq(buf, "sample")) {
		if (panel_extended()) {
			observed_pm = y2q_station_pm(-1);
			rc = 0;
		}
		goto out;
	}
	if (kstrtouint(buf, 10, &phase) || phase < 1 || phase > 8 ||
	    phase <= last_phase || sec < 553 + phase * 130 ||
	    sec >= 553 + phase * 130 + 8)
		goto out;
	target = (phase + 1) / 2;
	if (phase & 1) {
		if (!panel_extended() || active_test)
			goto out;
		active_test = target;
	} else if (active_test != target) {
		goto out;
	}
	last_phase = phase; /* one attempt, including on a partial failure */
	pr_info("Y2QP phase=%u start sec=%u\n", phase, sec);
#if MODEL
	if (phase == 3 && fault("lab,power-hang"))
		schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
#endif
	rc = power_action(target, phase & 1);
	if (!(phase & 1) && !rc)
		active_test = REF;
	pr_info("Y2QP phase=%u rc=%d pm=%d xo=%d limit=0\n",
		phase, rc, observed_pm, measured_xo());
out:
	if (rc < 0)
		pr_warn("Y2QP check=command rc=%d sec=%u last=%d active=%d limit=ordered_admitted_slot\n",
			rc, sec, last_phase, active_test);
	mutex_unlock(&probe_lock);
	return rc ?: n;
}

static ssize_t probe_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	u64 calls = 0, usec = 0;
	int cpu, n;

	if (!mutex_trylock(&probe_lock))
		return -EBUSY;
	cpu = y2q_idle1(-1, &calls, &usec);
	n = sysfs_emit(buf, "active=%d pm=%d xo=%d cpu1=%d entries=%llu residency_us=%llu trim=%d polls=%u reduced=%u bcm_errors=%d\n",
		       active_test, observed_pm, measured_xo(), cpu, calls, usec,
		       READ_ONCE(trim_applied), READ_ONCE(polls), READ_ONCE(reductions), atomic_read(&y2q_bcm_errors));
	mutex_unlock(&probe_lock);
	return n;
}
static struct kobj_attribute probe_attr = __ATTR(y2q_probe, 0600, probe_show, probe_store);

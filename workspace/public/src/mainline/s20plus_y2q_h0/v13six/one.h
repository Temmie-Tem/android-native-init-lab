// SPDX-License-Identifier: GPL-2.0-only
/* Only included in a separate, explicitly selected board build.
 * After the ordinary 552 s decision, with no new userspace control.
 * The unchanged guardian never joins or feeds this thread.
 */
#if MODEL
#error The service fixture uses the unmodified base kernel
#endif
#if defined(SIX_FABRIC)
extern atomic_t y2q_bcm_errors;
static int six_select(void)
{
	int errors = atomic_read(&y2q_bcm_errors);
	u32 before = READ_ONCE(reductions);
	bool ok;

	if (!smp_load_acquire(&bandwidth_ready))
		return -ENODEV;
	WRITE_ONCE(trim, true);
	msleep(5000);
	ok = READ_ONCE(trim_applied) && READ_ONCE(reductions) > before &&
		atomic_read(&y2q_bcm_errors) == errors;
	if (!ok)
		WRITE_ONCE(trim, false);
	pr_info("Y2Q six check=fabric value=%u limit=positive bcm_delta=%d limit=0\n",
		READ_ONCE(reductions) - before, atomic_read(&y2q_bcm_errors) - errors);
	return ok ? 0 : -EIO;
}
#elif defined(SIX_WIFI_FAST) || defined(SIX_WIFI_OFF)
extern int y2q_station_pm(int set);
static int six_select(void)
{
	int goal = IS_ENABLED(SIX_WIFI_FAST) ? 2 : 0;
	int old = y2q_station_pm(-1), rc, now;

	if (old != 0 && old != 2) {
		pr_info("Y2Q six check=station_pm value=%d limit=0_or_2\n", old);
		return -EOPNOTSUPP;
	}
	rc = old == goal ? 0 : y2q_station_pm(goal);
	now = y2q_station_pm(-1);
	pr_info("Y2Q six check=station_pm old=%d value=%d limit=%d\n", old, now, goal);
	return rc ?: (now == goal ? 0 : -EIO);
}
#elif defined(SIX_DISPLAY_XO)
static int six_select(void)
{
	int rc = switch_xo(true);

	pr_info("Y2Q six check=display_xo value=%d limit=0\n", measured_xo());
	if (rc && xo_owned)
		pr_info("Y2Q six check=xo_restore value=%d limit=0\n", switch_xo(false));
	return rc;
}
#elif defined(SIX_CPU1)
extern int y2q_idle1(int change, u64 *calls, u64 *usec);
static int six_select(void)
{
	u64 start, last, t0, t1;
	int rc = y2q_idle1(1, &start, &t0);

	if (rc != 1)
		return rc < 0 ? rc : -EIO;
	msleep(5000);
	rc = y2q_idle1(-1, &last, &t1);
	if (rc == 1 && last > start && t1 > t0) {
		pr_info("Y2Q six CPU1 entries=%llu us=%llu\n", last-start, t1-t0);
		return 0;
	}
	pr_info("Y2Q six check=cpu1_usage value=%d limit=enabled_with_residency disable=%d\n",
		rc, y2q_idle1(0, &last, &t1));
	return -EIO;
}
#else
#error No power candidate selected
#endif

static int six_worker(void *data)
{
	unsigned int sec;
	int rc;

	while ((sec = ktime_get_seconds()) < 560 && !READ_ONCE(stopped))
		msleep(1000);
	if (sec >= 570 || READ_ONCE(stopped) || READ_ONCE(server_end) != 21600 ||
	    !panel_extended()) {
		pr_info("Y2Q six check=admission value=%u limit=extended_560_to_569\n", sec);
		return 0;
	}
	pr_info("Y2Q six selected power trial start\n");
	rc = six_select();
	pr_info("Y2Q six check=power value=%d limit=0\n", rc);
	return 0;
}

static int __init six_start(void)
{
	if (READ_ONCE(owner) && !IS_ERR(kthread_run(six_worker, NULL, "y2q-six")))
		return 0;
	pr_warn("Y2Q six check=worker value=unavailable limit=ready\n");
	return 0;
}
late_initcall_sync(six_start);

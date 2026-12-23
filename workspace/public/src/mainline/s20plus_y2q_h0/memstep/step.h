// SPDX-License-Identifier: GPL-2.0
/* Included after the long-off CPU, cooling and ICC definitions. */
extern void y2q_finite_floors(void);
extern int y2q_bcm_show(char *buf, int pos);
extern bool y2q_bcm_failed(void);
extern bool y2q_top_l3;

static void cancel_step(const char *reason)
{
	unsigned int old;

	spin_lock(&step_lock);
	old = wanted;
	if (old) {
		WRITE_ONCE(unlocked, false);
		WRITE_ONCE(wanted, NORMAL);
		sequence++;
	}
	spin_unlock(&step_lock);
	if (old) {
		pr_info("Y2Q_STEP end=%s reason=%s\n", phases[old], reason);
		schedule_work(&update_limits);
	}
}

static void expire_step(struct work_struct *work)
{
	if (time_after_eq(jiffies, READ_ONCE(until)))
		cancel_step("expired");
}

static void watch_step(int peak, bool complete)
{
	bool ok = complete && peak < 58000 && !READ_ONCE(cooling);

	WRITE_ONCE(armed_step, ok);
	if (!ok)
		cancel_step("thermal");
}

static int select_step(unsigned int mode)
{
	int rc = 0;

	if (!mode) {
		cancel_step("off");
		return 0;
	}
	spin_lock(&step_lock);
	if (wanted || applied)
		rc = -EBUSY;
	else if (!fresh() || !armed_step || cooling || ktime_get_seconds() >= 510 ||
		 !smp_load_acquire(&paths_seen) || READ_ONCE(bw_result))
		rc = -EAGAIN;
	else if (mode >= L3_HIGH && !READ_ONCE(y2q_top_l3))
		rc = -ERANGE;
	else if (mode >= CPU_HIGH && !caps_ok)
		rc = -ENODEV;
	else if (mode == OPP && !opp_ok)
		rc = -ENODATA;
	else {
		WRITE_ONCE(until, jiffies + 30 * HZ);
		memset(observed_max, 0, sizeof(observed_max));
		sequence++;
		WRITE_ONCE(wanted, mode);
		mod_delayed_work(system_unbound_wq, &expiry, 30 * HZ);
	}
	spin_unlock(&step_lock);
	if (!rc)
		pr_info("Y2Q_STEP begin=%s seconds=30\n", phases[mode]);
	return rc;
}

static ssize_t step_store(struct kobject *k, struct kobj_attribute *a,
			  const char *buf, size_t len)
{
	int i, rc;

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)))
		return -EPERM;
	for (i = 0; i < PHASES; i++)
		if (len == strlen(phases[i]) + 1 && buf[len - 1] == '\n' &&
		    !memcmp(buf, phases[i], len - 1)) {
			rc = select_step(i);
			return rc ? rc : len;
		}
	return -EINVAL;
}
static struct kobj_attribute step_attr = __ATTR(y2q_step, 0200, NULL, step_store);

static void setup_step(void)
{
	if (sysfs_create_file(kernel_kobj, &step_attr.attr) ||
	    sysfs_file_change_owner(kernel_kobj, "y2q_step", KUIDT_INIT(1000), KGIDT_INIT(1000)))
		pr_warn("Y2Q_STEP control unavailable\n");
}

static int show_step(char *buf, int pos)
{
	int i, n = pos;
	u32 current_khz[3] = {}, peak[3], max_khz[3] = {};
	unsigned int req, done, seq, remaining = 0;
	unsigned long now;

	spin_lock(&step_lock);
	req = wanted;
	done = applied;
	seq = sequence;
	now = jiffies;
	if (req && time_before(now, until))
		remaining = jiffies_to_msecs(until - now);
	memcpy(peak, observed_max, sizeof(peak));
	spin_unlock(&step_lock);
	if (smp_load_acquire(&paths_seen))
		for (i = 0; i < DOMAINS; i++) {
			current_khz[i] = READ_ONCE(domains[i].request_khz);
			max_khz[i] = domains[i].ceiling;
		}
	n += sysfs_emit_at(buf, n, "step=%s applied=%s seq=%u left_ms=%u cpu_high=%u top_l3=%u opp_ok=%u\n",
		phases[req], phases[done], seq, remaining, cpu_live(), READ_ONCE(y2q_top_l3),
		READ_ONCE(opp_ok));
	n += sysfs_emit_at(buf, n, "cpu_kHz=%u/%u/%u peak_kHz=%u/%u/%u lut_max_kHz=%u/%u/%u\n",
		current_khz[0], current_khz[1], current_khz[2], peak[0], peak[1], peak[2],
		max_khz[0], max_khz[1], max_khz[2]);
	return n - pos + y2q_bcm_show(buf, n);
}

static u32 to_kbps(u32 mib)
{
	return div_u64((u64)mib * SZ_1M, 1000);
}

/* Fixed windows deliberately hold the other variables constant. */
static int step_targets(unsigned int mode, u32 *req)
{
	int i;

	if (mode && mode != OPP) {
		req[DDR] = to_kbps(mode >= MEMORY ? 6881 : 5931);
		req[LLCC] = to_kbps(mode >= CACHE ? 14236 : 12298);
		req[L3] = (mode >= L3_HIGH ? 1612800U : 1228800U) * 32;
		return 0;
	}
	for (i = 0; i < DOMAINS; i++) {
		struct domain *d = domains + i;
		u32 khz = READ_ONCE(d->request_khz), rate[PATH_COUNT] = {};
		unsigned int j;

		if (!khz || khz > d->ceiling || READ_ONCE(d->failed))
			return -EIO;
		requirements(i, khz, rate);
		if (mode == OPP) {
			for (j = 0; j < d->count; j++)
				if (d->table[j].frequency == khz)
					break;
			if (j == d->count)
				return -EINVAL;
			j = d->table[j].driver_data;
			rate[DDR] = min(d->bw[j][0], to_kbps(7980));
			rate[L3] = d->bw[j][1];
		}
		for (j = 0; j < PATH_COUNT; j++)
			req[j] = max(req[j], rate[j]);
	}
	return 0;
}

static void publish_step(unsigned int mode, unsigned int seq)
{
	bool update = false;
	int i;

	spin_lock(&step_lock);
	if (seq == sequence && wanted == mode) {
		for (i = 0; i < DOMAINS; i++)
			observed_max[i] = max(observed_max[i], READ_ONCE(domains[i].request_khz));
		if (applied != mode) {
			applied = mode;
			if (mode >= CPU_HIGH && fresh() && armed_step && time_before(jiffies, until)) {
				WRITE_ONCE(unlocked, true);
				update = true;
			}
			pr_info("Y2Q_STEP applied=%s seq=%u\n", phases[mode], seq);
		}
	}
	spin_unlock(&step_lock);
	if (update)
		schedule_work(&update_limits);
}

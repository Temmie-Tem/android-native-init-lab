// SPDX-License-Identifier: GPL-2.0-only
#include <linux/cpufreq.h>
#include <linux/kernel_stat.h>
#include <linux/pm_qos.h>
#include <linux/thermal.h>

struct s4_mon {
	atomic_t irq;
	unsigned int vote;
	bool ready, failed;
};
static struct s4_mon s4_mon[2];

void s4_monitor(struct device *dev, int event, u32 value)
{
	struct s4_mon *m;

	if (of_device_is_compatible(dev->of_node, "qcom,sm8450-cpu-bwmon"))
		m = &s4_mon[0];
	else if (of_device_is_compatible(dev->of_node, "qcom,sm8450-llcc-bwmon"))
		m = &s4_mon[1];
	else
		return;
	switch (event) {
	case 0: WRITE_ONCE(m->ready, true); break;
	case 1: atomic_inc(&m->irq); break;
	case 2:
		WRITE_ONCE(m->vote, value);
		WRITE_ONCE(m->failed, false);
		break;
	case 3: WRITE_ONCE(m->failed, true); break;
	case 4: WRITE_ONCE(m->ready, false); break;
	}
}

/* Silence while idle is inconclusive. A missing or unproved path earns
 * a medium floor only while busy, including two seconds of hysteresis. */
static unsigned int s4_faults(void)
{
	unsigned int mask = 0, i;

	for (i = 0; i < 2; i++) {
		struct s4_mon *m = s4_mon + i;

		if (!READ_ONCE(m->ready))
			mask |= BIT(i);
		else if (READ_ONCE(m->failed))
			mask |= BIT(i + 4);
		else if (!atomic_read(&m->irq) || !READ_ONCE(m->vote))
			mask |= BIT(i + 2);
	}
	return mask;
}

static int s4_floor(bool busy)
{
	bool need = busy && s4_faults();
	int rc;

	mutex_lock(&s3_lock);
	rc = s3_paths();
	if (!rc && need != s4_rescue) {
		s4_rescue = need;
		if (!s3_level) {
			rc = s3_change(0);
			if (rc)
				s4_rescue = !need;
		}
	}
	mutex_unlock(&s3_lock);
	return rc;
}

static void s4_watch(struct work_struct *work);
static DECLARE_DELAYED_WORK(s4_demand_work, s4_watch);

static void s4_watch(struct work_struct *work)
{
	static u64 old_idle[8], old_wall[8];
	static unsigned long busy_until;
	unsigned int cpu;
	bool busy = false;

	for (cpu = 0; cpu < 8; cpu++) {
		u64 wall = 0, idle = get_cpu_idle_time_us(cpu, &wall);

		if (idle == U64_MAX)
			continue;
		if (old_wall[cpu] && wall > old_wall[cpu] && idle >= old_idle[cpu] &&
		    2 * (idle - old_idle[cpu]) < wall - old_wall[cpu])
			busy = true;
		old_idle[cpu] = idle;
		old_wall[cpu] = wall;
	}
	if (busy)
		busy_until = jiffies + 2 * HZ;
	s4_floor(busy || (busy_until && time_before(jiffies, busy_until)));
	schedule_delayed_work(&s4_demand_work, msecs_to_jiffies(250));
}

/* Independent of the resident's 17-channel hard stop. Use a separate
 * FREQ_QOS_MAX client for each live policy. Never set a clock or voltage. */
struct s4_cap {
	struct freq_qos_request request;
	unsigned int row[5];
	unsigned int applied;
};
static struct s4_cap s4_caps[3];
static unsigned int s4_level;
static int s4_peak, s4_errors;
static unsigned long s4_last;
static struct freq_constraints s4_fake[3];

static int s4_attach(unsigned int i)
{
	static const unsigned int first[] = { 0, 4, 7 };
	static const unsigned int mask[] = { 15, 112, 128 };
	static const unsigned int pct[] = { 100, 70, 45, 20, 0 };
	struct s4_cap *q = &s4_caps[i];
	struct cpufreq_frequency_table *f;
	struct cpufreq_policy *p;
	unsigned int min_khz = UINT_MAX, max_khz = 0, n;
	int ret = -EINVAL;

	if (freq_qos_request_active(&q->request))
		return 0;
	if (s3_virtual) {
		freq_constraints_init(&s4_fake[i]);
		for (n = 1; n <= 4; ++n)
			q->row[n] = (5 - n) * 300000;
		return freq_qos_add_request(&s4_fake[i], &q->request,
					    FREQ_QOS_MAX, FREQ_QOS_MAX_DEFAULT_VALUE);
	}
	p = cpufreq_cpu_get(first[i]);
	if (!p)
		return -ENODEV;
	if (!p->freq_table || cpumask_bits(p->related_cpus)[0] != mask[i])
		goto put;
	cpufreq_for_each_valid_entry(f, p->freq_table) {
		if ((f->flags & CPUFREQ_BOOST_FREQ) || !f->frequency)
			continue;
		min_khz = min(min_khz, f->frequency);
		max_khz = max(max_khz, f->frequency);
	}
	if (min_khz >= max_khz)
		goto put;
	for (n = 1; n <= 4; n++) {
		unsigned int ceiling = min_khz + (max_khz - min_khz) * pct[n] / 100;

		q->row[n] = min_khz;
		cpufreq_for_each_valid_entry(f, p->freq_table)
			if (!(f->flags & CPUFREQ_BOOST_FREQ) && f->frequency <= ceiling)
				q->row[n] = max(q->row[n], f->frequency);
	}
	ret = freq_qos_add_request(&p->constraints, &q->request,
				   FREQ_QOS_MAX, FREQ_QOS_MAX_DEFAULT_VALUE);
put:
	cpufreq_cpu_put(p);
	return ret;
}

static void s4_heat(int peak, bool complete)
{
	unsigned int old = READ_ONCE(s4_level), level = old, i;
	unsigned int bad = 0;

	if (!complete || peak >= 63500)
		level = 4;
	else if (peak >= 58000)
		level = max(old, 1U + (peak - 58000) / 2000);
	else if (peak < 54000 && old && time_after_eq(jiffies, s4_last + 2 * HZ))
		level--;
	WRITE_ONCE(s4_peak, complete ? peak : -1);
	if (level != old || peak >= 54000 || !complete)
		s4_last = jiffies;
	for (i = 0; i < ARRAY_SIZE(s4_caps); i++) {
		struct s4_cap *q = s4_caps + i;
		unsigned int khz;

		if (s4_attach(i) < 0) {
			bad |= BIT(i);
			continue;
		}
		khz = q->row[level];
		if (khz == q->applied)
			continue;
		if (freq_qos_update_request(&q->request, khz ?: FREQ_QOS_MAX_DEFAULT_VALUE) < 0) {
			bad |= BIT(i);
			continue;
		}
		WRITE_ONCE(q->applied, khz);
	}
	WRITE_ONCE(s4_errors, bad);
	WRITE_ONCE(s4_level, level);
	if (old != level)
		pr_info_ratelimited("S4_COOL peak=%d level=%u bad=%u\n", peak, level, bad);
}

static void s4_cool(struct work_struct *work);
static DECLARE_DELAYED_WORK(s4_thermal_work, s4_cool);

static void s4_cool(struct work_struct *work)
{
	unsigned int i;
	int t, peak = 0;

	for (i = 0; i < ARRAY_SIZE(s4_zones); i++) {
		struct thermal_zone_device *tz = thermal_zone_get_zone_by_name(s4_zones[i]);

		if (IS_ERR(tz) || thermal_zone_get_temp(tz, &t) || t < 1000 || t > 125000)
			break;
		peak = max(peak, t);
	}
	s4_heat(peak, i == ARRAY_SIZE(s4_zones));
	schedule_delayed_work(&s4_thermal_work, msecs_to_jiffies(250));
}

static ssize_t status_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	unsigned int i;
	int n;

	mutex_lock(&s3_lock);
	n = s3_paths();
	if (n)
		n = sysfs_emit(buf, "mode=unavailable path_error=%d\n", n);
	else
		n = s3_status(buf);
	n += sysfs_emit_at(buf, n, "fault_mask=%u fallback=%u\n", s4_faults(), s4_rescue);
	mutex_unlock(&s3_lock);
	for (i = 0; i < 2; i++) {
		struct s4_mon *m = s4_mon + i;

		n += sysfs_emit_at(buf, n, "%s ready=%u irq=%d vote=%u failed=%u\n",
				   i ? "ddr" : "llcc", READ_ONCE(m->ready),
				   atomic_read(&m->irq), READ_ONCE(m->vote), READ_ONCE(m->failed));
	}
	n += sysfs_emit_at(buf, n, "peak_mC=%d cooling=%u qos_errors=%d cap_kHz=%u,%u,%u\n",
			   READ_ONCE(s4_peak), READ_ONCE(s4_level), READ_ONCE(s4_errors),
			   READ_ONCE(s4_caps[0].applied), READ_ONCE(s4_caps[1].applied),
			   READ_ONCE(s4_caps[2].applied));
	for (i = 0; i < ARRAY_SIZE(s4_samples); ++i)
		if (smp_load_acquire(&s4_samples[i][sizeof(s4_samples[i])-1]))
			n += sysfs_emit_at(buf, n, "%s\n", s4_samples[i]);
	return n;
}
static DEVICE_ATTR(status, 0400, status_show, NULL);

/* QEMU only. Drive the real ICC aggregation and frequency QoS APIs with
 * independent, simulated demand. No writable test interface on the board. */
static int __init s4_model(void)
{
	struct icc_path *a, *b;
	unsigned int i;
	int ret;

	a = icc_get(s3_dev, "chm_apps@server3", "qns_llcc@server3");
	b = icc_get(s3_dev, "llcc_mc@server3", "ebi@server3");
	if (IS_ERR_OR_NULL(a) || IS_ERR_OR_NULL(b))
		return -ENODEV;
	if (s4_faults() != 3 || s4_floor(true) || !s4_rescue ||
	    s3_ddr->reqs[1].peak_bw != S3_DDR_MEDIUM)
		return -EINVAL;
	for (i = 0; i < 2; ++i)
		s4_mon[i].ready = true;
	if (s4_faults() != 12 || s4_floor(false) || s4_rescue)
		return -EINVAL;
	for (i = 0; i < 2; ++i) {
		s4_mon[i].vote = i ? 2086000 : 4577000;
		atomic_inc(&s4_mon[i].irq);
	}
	if (s4_floor(true) || s4_rescue || s4_faults())
		return -EINVAL;
	ret = icc_set_bw(a, 0, 16265000) ?: icc_set_bw(b, 0, 12191000);
	if (ret || s3_change(1) || b->reqs[1].node->peak_bw != 12191000 ||
	    a->reqs[1].node->peak_bw != 16265000)
		return -EINVAL;
	if (icc_set_bw(a, 0, s4_mon[0].vote) || icc_set_bw(b, 0, s4_mon[1].vote) ||
	    b->reqs[1].node->peak_bw != S3_DDR_MEDIUM || s3_change(0) ||
	    b->reqs[1].node->peak_bw != 2086000)
		return -EINVAL;
	for (i = 1; i <= 4; ++i) {
		s4_heat(i == 4 ? 63500 : 56000 + i*2000, true);
		if (s4_level != i || s4_errors ||
		    freq_qos_read_value(&s4_fake[2], FREQ_QOS_MAX) != (5-i)*300000)
			return -EINVAL;
	}
	s4_heat(53000, true);
	if (s4_level != 4)
		return -EINVAL;
	for (i = 0; i < 4; ++i) {
		s4_last = jiffies - 3*HZ;
		s4_heat(53000, true);
	}
	if (s4_level || s4_errors || freq_qos_read_value(&s4_fake[2], FREQ_QOS_MAX)
	    != FREQ_QOS_MAX_DEFAULT_VALUE)
		return -EINVAL;
	for (i = 0; i < 4; ++i)
		s4_sample(i);
	pr_info("S4_MODEL missing silent demand floor cooling release PASS\n");
	return 0;
}

static int __init s4_start(void)
{
	if (s3_virtual)
		return s4_model();
	schedule_delayed_work(&s4_thermal_work, 4 * HZ);
	schedule_delayed_work(&s4_demand_work, 70 * HZ);
	return 0;
}

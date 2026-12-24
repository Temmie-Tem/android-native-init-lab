// SPDX-License-Identifier: GPL-2.0-only
/* Battery thermistor wpc_thm, SID4 ADC5 at 3100, channel 52. The stock DT
 * calls that PMIC pm8150l. This phone reads 51/26, which Linux names PM8150C.
 * Stock and Linux bind the ADC and GPIO by DT node, not by this identity, and
 * sc8180x-pmics.dtsi lists the same ADC5 at 3100 and GPIOs at c000 for it.
 * Same configuration bytes and conversion table as long/writes.h and
 * long/charge.h. Unlike them a failed sample ends neither the sampler nor
 * the evidence. The last step reached is reported, the next sweep retries.
 * S = Samsung qcom-spmi-adc5.c, L = Linux 7.2.11 qcom-spmi-adc5.c, lines.
 * Completion is REQ_STS clear and EOC set (S305-307, L209-211). Both allow
 * at least 100 ms, since other users of the converter queue (S80-89, L73-80). */
#include <linux/spmi.h>
#include <soc/qcom/qcom-spmi-pmic.h>

#define ADC_WAIT_NS (100 * NSEC_PER_MSEC)
#define BATTERY_CHANNEL 0x52

enum adc_step {
	ADC_NOT_STARTED, ADC_OK, ADC_NO_PMIC, ADC_SID0, ADC_SID4, ADC_BUS, ADC_BUSY,
	ADC_CONFIG, ADC_TIMEOUT, ADC_FAULT, ADC_STALE, ADC_RANGE, ADC_COLD, ADC_HOT,
	ADC_SPREAD, ADC_SLOW
};
static const char *const adc_step_name[] = {
	"not-started", "ok", "no-pmic", "sid0-id", "sid4-id", "bus", "entry-busy",
	"config", "timeout", "fault", "stale", "out-of-table", "cold", "hot",
	"spread", "slow"
};

/* Diagnostics only. No decision reads this structure. */
static struct {
	enum adc_step now, bad;
	int rc, uv, ground, first; /* rc: last bus error */
	u8 id[2], idle, entry, seen, end, cfg[5], pin[7];
	u16 code;
	u32 us, sweeps, good, failed;
} adc_info;

#if MODEL
#include "adc_model.h"
#else
static struct spmi_device *adc;
#define PM_PATH "/soc@0/spmi@c440000/pmic@0"

/* SID4 has no node in this board tree. Take the controller from SID0. */
static enum adc_step adc_open(void)
{
	struct device_node *np;
	struct spmi_device *pm;
	enum adc_step step = ADC_SID0;
	u8 who[2] = {};

	if (adc)
		return ADC_OK;
	np = of_find_node_by_path(PM_PATH);
	pm = np ? spmi_find_device_by_of_node(np) : NULL;
	of_node_put(np);
	if (!pm)
		return ADC_NO_PMIC;
	if (!pm->usid) {
		adc_info.rc = spmi_ext_register_readl(pm, 0x104, who, 2);
		if (!adc_info.rc && who[0] == 0x51 && who[1] == PM8150_SUBTYPE) {
			adc = spmi_device_alloc(pm->ctrl);
			step = adc ? ADC_OK : ADC_NO_PMIC;
			if (adc)
				adc->usid = 4;
		}
	}
	spmi_device_put(pm);
	return step;
}

static void adc_close(void)
{
	if (adc)
		spmi_device_put(adc);
	adc = NULL;
}

static int adc_reg_read(u16 addr, u8 *buf, int n)
{
	return spmi_ext_register_readl(adc, addr, buf, n);
}

static int adc_reg_write(u16 addr, u8 val)
{
	return spmi_ext_register_writel(adc, addr, &val, 1);
}
#endif

static bool adc_get(u16 addr, u8 *buf, int n)
{
	int rc = adc_reg_read(addr, buf, n);

	if (rc)
		adc_info.rc = rc;
	return !rc;
}

static bool adc_put(u16 addr, u8 val)
{
	int rc = adc_reg_write(addr, val);

	if (rc)
		adc_info.rc = rc;
	return !rc;
}

static enum adc_step adc_identify(void)
{
	enum adc_step step = adc_open();
	u8 who[2] = {};

	if (step != ADC_OK)
		return step;
	if (!adc_get(0x104, who, 2))
		return ADC_BUS;
	memcpy(adc_info.id, who, 2);
	if (who[0] != 0x51 || who[1] != PM8150C_SUBTYPE)
		return ADC_SID4;
	/* Bit 7 as firmware left it, before the first request. */
	if (!adc_get(0x3108, &adc_info.idle, 1))
		return ADC_BUS;
	/* GPIO5 carries wpc_thm. Report how firmware left the pin, no write. */
	if (adc_reg_read(0xc440, adc_info.pin, sizeof(adc_info.pin)))
		memset(adc_info.pin, 0xff, sizeof(adc_info.pin));
	return ADC_OK;
}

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

/* One stock single-shot request. *moved tells whether the status register
 * itself showed a new request. S and L do not require that transition. */
static enum adc_step convert(u8 channel, u64 limit, int *uv, bool *moved)
{
	u8 old[5], check[5], s, raw[2];
	u64 begin = ktime_get_ns(), stop = min(begin + ADC_WAIT_NS, limit);
	bool late;
	int i;

	for (;;) {
		late = ktime_get_ns() >= stop;
		if (!adc_get(0x3108, &s, 1))
			return ADC_BUS;
		if (!(s & 2))
			break;
		if (late)
			return ADC_BUSY;
		usleep_range(250, 400);
	}
	adc_info.entry = s;
	*moved = !(s & 1);
	if (!adc_get(0x3142, old, 5))
		return ADC_BUS;
	{
		const u8 b[] = { (old[0] & 0x83) | 0x18, old[1] & 0xf8, channel,
				 (old[3] & 0xf0) | 2, old[4] | 0x80 };

		for (i = 0; i < ARRAY_SIZE(b); i++)
			if (!adc_put(0x3142 + i, b[i]))
				return ADC_BUS;
	}
	if (!adc_get(0x3142, check, 5))
		return ADC_BUS;
	memcpy(adc_info.cfg, check, 5);
	/* Only the fields written above. Stock does not own the other bits. */
	if ((check[0] & 0x7c) != 0x18 || check[1] & 7 || check[2] != channel ||
	    (check[3] & 0xf) != 2 || !(check[4] & 0x80))
		return ADC_CONFIG;
	begin = ktime_get_ns();
	stop = min(begin + ADC_WAIT_NS, limit);
	if (!adc_put(0x3147, 0x80))
		return ADC_BUS;
	adc_info.seen = 0;
	/* 200 us settling and at least 139 us of conversion (S81). Without any
	 * status change wait out the longest unqueued conversion, 6827 us.
	 * This kernel ticks at 250 Hz without high resolution timers, so each
	 * sleep is 4 ms or more and only the first read can catch REQ_STS. */
	do {
		late = ktime_get_ns() >= stop;
		if (!adc_get(0x3108, &s, 1))
			return ADC_BUS;
		adc_info.seen |= BIT(s & 3);
		if ((s & 3) != 1)
			*moved = true;
		else if (ktime_get_ns() - begin >= (*moved ? 339 : 7000) * NSEC_PER_USEC)
			break;
		if (late) {
			adc_info.end = s;
			return ADC_TIMEOUT;
		}
		usleep_range(100, 200);
	} while (1);
	adc_info.end = s;
	adc_info.us = div_u64(ktime_get_ns() - begin, 1000);
	/* Neither S nor L uses bit 7 on this ADC generation, only on ADC7
	 * (S666, L377). Refuse it unless it was set before the first request. */
	if (s & ~adc_info.idle & 0x80)
		return ADC_FAULT;
	if (!adc_get(0x3144, &s, 1) || !adc_get(0x3150, raw, 2))
		return ADC_BUS;
	if (s != channel)
		return ADC_CONFIG;
	adc_info.code = get_unaligned_le16(raw);
	/* Negative codes read as zero, qcom-vadc-common.c scale functions. */
	*uv = adc_info.code & 0x8000 ? 0 :
	      div_u64((u64)adc_info.code * 1875000, 0x70e4);
	return ADC_OK;
}

/* Ground first. The result register must leave the thermistor range and come
 * back, which proves new data without trusting the status bits. */
static enum adc_step battery_temp(unsigned long start, int *mc)
{
	u64 limit = ktime_get_ns() + 450 * NSEC_PER_MSEC;
	int total = 0, low = INT_MAX, high = 0, n = 0, uv = 0, spare = 3;
	bool moved, ground;
	enum adc_step step, why;

	*mc = INT_MIN;
	adc_info.ground = -1;
	/* Report the first failure of a sweep. Later ones may follow from it. */
	why = convert(0, limit, &uv, &moved);
	ground = why == ADC_OK;
	if (ground) {
		adc_info.ground = uv;
		ground = uv < 138199;
	}
	/* The mux just left ground. One unjudged conversion lets the pull-up
	 * settle, since a low voltage reads as heat. The next five judge. */
	adc_info.first = convert(BATTERY_CHANNEL, limit, &uv, &moved) == ADC_OK ? uv : -1;
	while (n < 5) {
		if (time_after_eq(jiffies, start + HZ/2) || ktime_get_ns() >= limit)
			return why == ADC_OK ? ADC_SLOW : why;
		step = convert(BATTERY_CHANNEL, limit, &uv, &moved);
		if (step == ADC_OK && !ground && !moved)
			step = ADC_STALE;
		if (step != ADC_OK) {
			if (why == ADC_OK)
				why = step;
			adc_info.bad = step;
			adc_info.failed++;
			if (!spare--)
				return why;
			continue;
		}
		adc_info.uv = uv;
		*mc = to_mc(uv);
		if (*mc == INT_MIN)
			return ADC_RANGE;
		if (*mc > 40000)
			return ADC_HOT; /* never discard a hot sample as an outlier */
		if (*mc < 10000)
			return ADC_COLD;
		total += uv;
		low = min(low, uv);
		high = max(high, uv);
		n++;
	}
	*mc = INT_MIN;
	if (high - low > 50000)
		return ADC_SPREAD;
	*mc = to_mc((total - low - high) / 3);
	return time_after_eq(jiffies, start + HZ/2) ? ADC_SLOW : ADC_OK;
}

static unsigned long battery_valid;
static int battery_mc = INT_MIN;
static bool sampling;

/* A failed sweep withdraws validity at once and tries again. A hot sweep
 * raises the existing alarm. Only a complete good sweep restores validity. */
static int battery_monitor(void *unused)
{
	bool ready = false;

	while (!READ_ONCE(stopped) && !READ_ONCE(danger)) {
		unsigned long start = jiffies;
		int mc = INT_MIN;
		enum adc_step step = ready ? ADC_OK : adc_identify();

		if (step == ADC_OK) {
			ready = true;
			step = battery_temp(start, &mc);
		}
		adc_info.sweeps++;
		WRITE_ONCE(battery_mc, mc);
		if (step == ADC_HOT || (mc != INT_MIN && mc > 40000))
			smp_store_release(&danger, true);
		smp_store_release(&battery_valid, step == ADC_OK ? start ?: 1 : 0);
		if (step == ADC_OK)
			adc_info.good++;
		else
			adc_info.bad = step;
		if (READ_ONCE(adc_info.now) != step)
			pr_info("Y2Q battery %s rc=%d entry=%02x seen=%x end=%02x code=%04x uv=%d\n",
				adc_step_name[step], adc_info.rc, adc_info.entry,
				adc_info.seen, adc_info.end, adc_info.code, adc_info.uv);
		WRITE_ONCE(adc_info.now, step);
		msleep(step == ADC_OK ? 500 : 1000);
	}
	smp_store_release(&battery_valid, 0);
	adc_close();
	return 0;
}

static int battery_start(void)
{
	if (!sampling)
		sampling = !IS_ERR(kthread_run(battery_monitor, NULL, "y2q-therm"));
	return sampling ? 0 : -ENOMEM;
}

static bool battery_ok(void)
{
	unsigned long last = smp_load_acquire(&battery_valid);

	return last && time_before(jiffies, last + 2*HZ);
}

static ssize_t battery_show(char *buf, ssize_t n)
{
	return sysfs_emit_at(buf, n,
		"adc=%s last_fail=%s rc=%d sweeps=%u good=%u failed=%u uV=%d code=%04x ground_uV=%d first_uV=%d us=%u\n"
		"adc_idle_entry_seen_end=%02x,%02x,%x,%02x adc_cfg=%*ph sid4=%*ph gpio5_40_46=%*ph\n",
		adc_step_name[READ_ONCE(adc_info.now)], adc_step_name[READ_ONCE(adc_info.bad)],
		adc_info.rc, adc_info.sweeps, adc_info.good, adc_info.failed, adc_info.uv,
		adc_info.code, adc_info.ground, adc_info.first, adc_info.us, adc_info.idle, adc_info.entry, adc_info.seen,
		adc_info.end, 5, adc_info.cfg, 2, adc_info.id, 7, adc_info.pin);
}

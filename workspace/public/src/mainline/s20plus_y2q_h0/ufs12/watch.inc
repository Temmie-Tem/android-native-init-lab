// SPDX-License-Identifier: GPL-2.0-only
/* Included in the Debian1 base. One cached report, never a command file. */
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include <linux/regulator/consumer.h>
#include <linux/interconnect.h>
#include <linux/clk-provider.h>

static DEFINE_MUTEX(report_lock);
static char report[3500];
static int used;

void y2q_ufs_note(const char *fmt, ...) __printf(1, 2);
void y2q_ufs_note(const char *fmt, ...)
{
	va_list ap;

	mutex_lock(&report_lock);
	va_start(ap, fmt);
	used += vscnprintf(report + used, sizeof(report) - used, fmt, ap);
	va_end(ap);
	mutex_unlock(&report_lock);
}

bool y2q_permit(void);
bool y2q_permit(void)
{
	struct observation obs;
	const char *result = READ_ONCE(outcome);

	spin_lock(&cache_lock);
	obs = cache;
	spin_unlock(&cache_lock);
	return fresh() && !smp_load_acquire(&danger) && ktime_get_seconds() < 300 &&
		(!strcmp(result, "off_verified") || !strcmp(result, "already_off")) &&
		obs.charger_ok && !(obs.mode & 1) && ktime_get_seconds() - obs.sec < 4;
}

static ssize_t ufs_show(struct kobject *k, struct kobj_attribute *a, char *buf)
{
	int n;

	mutex_lock(&report_lock);
	n = sysfs_emit(buf, "U%d uptime=%llu\n%s", TRIAL, ktime_get_seconds(), report);
	mutex_unlock(&report_lock);
	return n;
}
static struct kobj_attribute ufs_attr = __ATTR(y2q_ufs, 0444, ufs_show, NULL);

#if !MODEL
extern bool y2q_stream_report(char *);
static struct device *held;
static struct clk *clks[11];
static const char * const names[] = {
	"ref", "ref_aux", "qref", "ref_clk", "iface_clk", "bus_aggr_clk",
	"core_clk", "core_clk_unipro", "tx_lane0_sync_clk", "rx_lane0_sync_clk",
	"rx_lane1_sync_clk",
};

static int y2q_ufs_vote(struct platform_device *pdev)
{
	static const struct {
		const char *id;
		int low, high, load;
	} rails[] = {
		{ "parent", 1200000, 1400000, 210000 },
		{ "vcc", 2504000, 2950000, 800000 },
		{ "vccq", 1200000, 1200000, 800000 },
		{ "vccq2", 1800000, 1920000, 800000 },
		{ "ref", 1200000, 1200000, 100 },
		{ "vdda-phy", 880000, 880000, 0 },
		{ "vdda-pll", 1200000, 1200000, 0 },
	};
	struct device *dev = &pdev->dev;
	struct regulator *s[ARRAY_SIZE(rails)];
	struct icc_path *ddr, *cpu;
	int i, rc;

	if (!of_machine_is_compatible("samsung,y2q") || !dev->pm_domain)
		return -ENODEV;
	/* Resolve everything before voting. No post-vote defer or retry. */
	for (i = 0; i < ARRAY_SIZE(s); i++) {
		s[i] = devm_regulator_get_optional(dev, rails[i].id);
		if (IS_ERR(s[i]))
			return PTR_ERR(s[i]);
	}
	for (i = 0; i < ARRAY_SIZE(clks); i++) {
		clks[i] = devm_clk_get(dev, names[i]);
		if (IS_ERR(clks[i]))
			return PTR_ERR(clks[i]);
	}
	ddr = devm_of_icc_get(dev, "ufs-ddr");
	cpu = devm_of_icc_get(dev, "cpu-ufs");
	if (IS_ERR_OR_NULL(ddr) || IS_ERR_OR_NULL(cpu))
		return -EPROBE_DEFER;
	pm_runtime_enable(dev);
	rc = pm_runtime_resume_and_get(dev);
	if (rc < 0)
		goto failed;
	for (i = 0; i < ARRAY_SIZE(s); i++) {
		if (rails[i].load && (TRIAL == 1 || i == 0 || i == 4)) {
			rc = regulator_set_load(s[i], rails[i].load);
			if (rc)
				goto failed;
		}
		rc = regulator_enable(s[i]);
		if (rc)
			goto failed;
		rc = regulator_get_voltage(s[i]);
		y2q_ufs_note("%s vote_uV=%d\n", rails[i].id, rc);
		if (rc < rails[i].low || rc > rails[i].high)
			goto failed;
	}
	if (icc_set_bw(ddr, 0, 7376) || icc_set_bw(cpu, 0, 1000))
		goto failed;
	/* Lane sources need PCS. Preserve existing gates until then. */
	for (i = 0; i < 8; i++) {
		rc = clk_prepare_enable(clks[i]);
		if (rc)
			goto failed;
	}
	y2q_ufs_note("holds=ok\n");
	smp_store_release(&held, dev);
	return 0;
failed:
	y2q_ufs_note("holds=stop index=%d rc=%d\n", i, rc);
	return 0;
}
static const struct of_device_id hold_ids[] = {
	{ .compatible = "samsung,y2q-ufs-hold" }, {}
};
static struct platform_driver hold_driver = {
	.probe = y2q_ufs_vote,
	.driver = { .name = "y2q-ufs-hold", .of_match_table = hold_ids,
		    .suppress_bind_attrs = true },
};
builtin_platform_driver(hold_driver);

static int sample_hci(void)
{
	void __iomem *h, *p;
	unsigned i;
	u32 pcs;
	int rc = -ENODEV;
	char routes[550];

	if (!smp_load_acquire(&held))
		return -ENODEV;
	y2q_stream_report(routes);
	y2q_ufs_note("%s", routes);
	h = ioremap(0x1d84000, 0x3000);
	p = ioremap(0x1d87000, 0x1000);
	if (!h || !p)
		goto done;
	pcs = readl(p + 0xd80);
	y2q_ufs_note("pcs=%x start=%x power=%x swreset=%x\n", pcs, readl(p + 0xc00),
		 readl(p + 0xc04), readl(p + 0xc08));
	for (i = 0; i < ARRAY_SIZE(clks); i++) {
		unsigned long rate;

		if (i >= 8 && TRIAL == 1 && (pcs & 1) && clk_prepare_enable(clks[i]))
			goto done;
		rate = clk_get_rate(clks[i]);
		y2q_ufs_note("%s hz=%lu enabled=%d\n", names[i], rate, __clk_is_enabled(clks[i]));
		if ((i == 0 || i == 3) && rate != 19200000)
			goto done;
		if ((i == 6 || i == 7) && (rate > 300000000 || rate < 37500000))
			goto done;
	}
	for (i = 0; i < 2; i++) {
		y2q_ufs_note("cap=%x ver=%x hce=%x hcs=%x ie=%x is=%x ahit=%x hw=%x param=%x run=%x/%x db=%x/%x\n",
			 readl(h), readl(h+8), readl(h+0x34), readl(h+0x30),
			 readl(h+0x24), readl(h+0x20), readl(h+0x18), readl(h+0xe4),
			 readl(h+0xd0), readl(h+0x60), readl(h+0x80), readl(h+0x58), readl(h+0x78));
		if (readl(h) != 0x1587031f || readl(h+8) != 0x300 ||
		    readl(h+0x58) || readl(h+0x78) || readl(h+0x24))
			goto done;
		if (!i)
			msleep(100);
	}
	rc = 0;
done:
	if (p)
		iounmap(p);
	if (h)
		iounmap(h);
	return rc;
}
#endif

#if TRIAL == 2
extern int y2q_cold(void);
#endif
static int ufs_worker(void *unused)
{
	int rc;

	wait_for_completion(&services);
	while (ktime_get_seconds() < 220 && !READ_ONCE(stopped) &&
	       (ktime_get_seconds() < 35 || !y2q_permit()))
		msleep(200);
	if (!y2q_permit()) {
		y2q_ufs_note("stop=admission\n");
		return 0;
	}
#if MODEL
	rc = 0;
	y2q_ufs_note("model only, no board MMIO\n");
#else
	rc = sample_hci();
#endif
	y2q_ufs_note("sample=%d\n", rc);
#if TRIAL == 2
	if (!rc && y2q_permit())
		rc = y2q_cold();
#endif
	y2q_ufs_note("worker=%d\n", rc);
	pr_info("Y2Q_UFS U%d worker=%d\n", TRIAL, rc);
	return 0;
}

static int __init y2q_observe(void)
{
	if (!of_machine_is_compatible("samsung,y2q"))
		return -ENODEV;
	if (sysfs_create_file(kernel_kobj, &ufs_attr.attr))
		return -ENOMEM;
	return PTR_ERR_OR_ZERO(kthread_run(ufs_worker, NULL, "y2q-ufs"));
}
late_initcall_sync(y2q_observe);

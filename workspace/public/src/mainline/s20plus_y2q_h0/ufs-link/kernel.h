// SPDX-License-Identifier: GPL-2.0-only
#include <linux/clk.h>
#include <linux/delay.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include <linux/regulator/consumer.h>
#include <ufs/ufshci.h>
#include "y2q-link.h"

#if IS_ENABLED(CONFIG_BLOCK) || IS_ENABLED(CONFIG_SCSI) || IS_ENABLED(CONFIG_SCSI_UFSHCD)
#error "y2q link trial requires a kernel without storage discovery"
#endif

static struct y2q_link_report y2q_report = { .state = "idle" };
static DEFINE_MUTEX(y2q_link_lock);
static bool y2q_consumed;

static u32 y2q_read(void *ctx, unsigned int reg) { return readl((void __iomem *)ctx + reg); }
static void y2q_write(void *ctx, unsigned int reg, u32 value) { writel(value, (void __iomem *)ctx + reg); }
static void y2q_pause(void) { usleep_range(1000, 1500); }

static void y2q_hci_link(void __iomem *base)
{
	struct y2q_hci io = { base, y2q_read, y2q_write, y2q_pause };
	y2q_link_once(&io, &y2q_report);
}

static int y2q_bind(struct platform_device *pdev)
{
	return devm_pm_runtime_enable(&pdev->dev);
}

static const struct of_device_id y2q_match[] = {
	{ .compatible = "samsung,y2q-ufs-link-trial" }, { }
};
static struct platform_driver y2q_driver = {
	.probe = y2q_bind,
	.prevent_deferred_probe = true,
	.driver = { .name = "y2q-ufs-link", .of_match_table = y2q_match,
		    .suppress_bind_attrs = true, .probe_type = PROBE_FORCE_SYNCHRONOUS },
};

static void y2q_warm_link(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct resource *res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	static const char * const supply[] = { "vcc", "vccq", "vccq2" };
	static const char * const clock[] = { "core_clk", "bus_aggr_clk", "iface_clk",
		"core_clk_unipro", "ref_clk", "tx_lane0_sync_clk", "rx_lane0_sync_clk",
		"rx_lane1_sync_clk" };
	void __iomem *base;
	unsigned int i;

	y2q_report.state = "resource";
	if (!res || res->start != 0x1d84000 || resource_size(res) != 0x3000)
		return;
	y2q_report.state = "power";
	if (!dev->pm_domain || pm_runtime_resume_and_get(dev) < 0)
		return;
	/* Fixed consumer votes, retained until reboot. No rail cycle or PHY calibration. */
	for (i = 0; i < ARRAY_SIZE(supply); ++i) {
		struct regulator *reg = devm_regulator_get_optional(dev, supply[i]);
		if (IS_ERR(reg) || regulator_enable(reg))
			return;
	}
	y2q_report.state = "clocks";
	for (i = 0; i < ARRAY_SIZE(clock); ++i) {
		struct clk *clk = devm_clk_get(dev, clock[i]);
		if (IS_ERR(clk) || clk_prepare_enable(clk))
			return;
	}
	y2q_report.state = "resource";
	base = devm_ioremap_resource(dev, res);
	if (IS_ERR(base))
		return;
	/* Refuse controllers with a different queue architecture. */
	switch (readl(base + REG_UFS_VERSION)) {
	case 0x210: case 0x300: case 0x310:
		y2q_hci_link(base);
		break;
	default:
		y2q_report.state = "version";
	}
}

static void y2q_board_attempt(void)
{
	struct device_node *np;
	struct platform_device *pdev;
	bool bound;

	y2q_report.state = "no-controller";
	if (!of_machine_is_compatible("samsung,y2q"))
		return;
	np = of_find_node_by_path("/soc@0/ufshc@1d84000");
	if (!np || !of_device_is_compatible(np, "samsung,y2q-ufs-link-trial") ||
	    !of_device_is_available(np)) {
		of_node_put(np);
		return;
	}
	pdev = of_find_device_by_node(np);
	of_node_put(np);
	if (!pdev)
		return;
	y2q_report.state = "register-failed";
	if (!platform_driver_register(&y2q_driver)) {
		y2q_report.state = "unbound";
		device_lock(&pdev->dev);
		bound = pdev->dev.driver == &y2q_driver.driver;
		if (bound)
			y2q_warm_link(pdev);
		device_unlock(&pdev->dev);
		if (!bound)
			platform_driver_unregister(&y2q_driver);
	}
	put_device(&pdev->dev);
}

static ssize_t y2q_link_store(struct kobject *kobj, struct kobj_attribute *attr,
			      const char *buf, size_t count)
{
	if (task_pid_nr(current) != 1 || count != 6 || memcmp(buf, "start\n", 6))
		return -EINVAL;
	mutex_lock(&y2q_link_lock);
	if (y2q_consumed) {
		mutex_unlock(&y2q_link_lock);
		return -EALREADY;
	}
	y2q_consumed = true;
	y2q_board_attempt();
	mutex_unlock(&y2q_link_lock);
	return count;
}

static ssize_t y2q_link_show(struct kobject *kobj, struct kobj_attribute *attr, char *buf)
{
	ssize_t n;
	mutex_lock(&y2q_link_lock);
	n = sysfs_emit(buf, "%s %u %08x %08x %02x %08x\n", y2q_report.state, y2q_report.sent,
		       y2q_report.before, y2q_report.interrupt, y2q_report.code, y2q_report.after);
	mutex_unlock(&y2q_link_lock);
	return n;
}
static struct kobj_attribute y2q_link_attr = __ATTR(y2q_link, 0600, y2q_link_show, y2q_link_store);

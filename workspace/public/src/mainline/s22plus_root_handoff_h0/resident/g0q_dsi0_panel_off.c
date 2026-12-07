// SPDX-License-Identifier: GPL-2.0-only
/*
 * One post-service FYG8 g0q DSI0 panel-off attempt on the inherited, reset-free
 * bootloader link. Successor to g0q_oled_supply_probe: same overlay pattern and
 * coordinator slot. The power and interconnect references are kept for the
 * boot lifetime; the module has no exit and cannot be unloaded.
 */
#include <linux/device.h>
#include <linux/interconnect.h>
#include <linux/interrupt.h>
#include <linux/io.h>
#include <linux/irq.h>
#include <linux/irqdomain.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/of_irq.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include "g0q_dsi0_panel_off.h"
#include "g0q_dsi0_panel_off_overlay.h"

#define OFF_NODE "/g0q-dsi0-panel-off"
#define GCC_NODE "/soc@0/clock-controller@100000"
#define MDSS_NODE "/soc@0/display-subsystem@ae00000"
#define MDSS_ICC_PEAK_KBPS 74000 /* msm_mdss.c data_74k for qcom,sm8450-mdss */

struct off_window {
	u32 pa, size;
	void __iomem *base;
};

static struct off_priv {
	struct platform_device *pdev, *bank;
	bool bank_locked;
	struct icc_path *cfg;
	struct off_window win[6];
} priv;

static struct g0q_off_ctx ctx;

static int result_get(char *buf, const struct kernel_param *unused)
{
	return g0q_off_format(&ctx, buf);
}
static const struct kernel_param_ops result_ops = { .get = result_get };
module_param_cb(result, &result_ops, NULL, 0400);

static void __iomem *off_addr(u32 pa)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(priv.win); i++)
		if (priv.win[i].base && pa >= priv.win[i].pa &&
		    pa - priv.win[i].pa <= priv.win[i].size - 4)
			return priv.win[i].base + (pa - priv.win[i].pa);
	return NULL;
}

static u32 off_rd(struct g0q_off_ctx *c, u32 pa)
{
	void __iomem *a = off_addr(pa);

	if (WARN_ON(!a))
		return ~0U; /* treated as an incomplete read, never dereferenced */
	return readl(a);
}

static void off_wr(struct g0q_off_ctx *c, u32 pa, u32 v)
{
	void __iomem *a = off_addr(pa);

	if (!WARN_ON(!a))
		writel_relaxed(v, a);
}

static const struct g0q_off_io off_io = { off_rd, off_wr };

static bool reg_is(struct device_node *np, int index, u32 start, u32 size)
{
	struct resource r;

	return !of_address_to_resource(np, index, &r) && r.start == start &&
	       resource_size(&r) == size;
}

/* Expected live OF identity; a disabled node normally has no platform device. */
static int node_free(const char *path, const char *compat, const u32 (*regs)[2],
		     unsigned int nregs)
{
	struct device_node *np = of_find_node_by_path(path);
	struct platform_device *pdev;
	int ret = 0;
	unsigned int i;

	if (!np || !of_device_is_compatible(np, compat)) {
		ret = G0Q_SKIP_NODE;
		goto out;
	}
	for (i = 0; i < nregs; i++)
		if (!reg_is(np, i, regs[i][0], regs[i][1])) {
			ret = G0Q_SKIP_NODE;
			goto out;
		}
	pdev = of_find_device_by_node(np);
	if (pdev) {
		if (READ_ONCE(pdev->dev.driver))
			ret = G0Q_SKIP_DRIVER_BOUND;
		platform_device_put(pdev);
	}
out:
	of_node_put(np);
	return ret;
}

static int off_owners(struct g0q_off_ctx *c)
{
	static const u32 mdss[][2] = { { 0x0ae00000, 0x1000 } };
	static const u32 dpu[][2] = { { 0x0ae01000, 0x8f000 } };
	static const u32 dsi0[][2] = { { 0x0ae94000, 0x400 } };
	static const u32 dsi1[][2] = { { 0x0ae96000, 0x400 } };
	static const u32 phy0[][2] = { { 0x0ae94400, 0x200 }, { 0x0ae94600, 0x280 },
				       { 0x0ae94900, 0x260 } };
	static const u32 phy1[][2] = { { 0x0ae96400, 0x200 }, { 0x0ae96600, 0x280 },
				       { 0x0ae96900, 0x260 } };
	struct device *dev = &priv.pdev->dev;
	struct device_node *np, *expected;
	struct resource *res;
	int ret;

	if (!dev->pm_domain || !of_node_name_eq(dev->of_node, "g0q-dsi0-panel-off"))
		return G0Q_SKIP_NODE;
	if ((ret = node_free(MDSS_NODE, "qcom,sm8450-mdss", mdss, 1)) ||
	    (ret = node_free(MDSS_NODE "/display-controller@ae01000", "qcom,sm8450-dpu", dpu, 1)) ||
	    (ret = node_free(MDSS_NODE "/dsi@ae94000", "qcom,sm8450-dsi-ctrl", dsi0, 1)) ||
	    (ret = node_free(MDSS_NODE "/dsi@ae96000", "qcom,sm8450-dsi-ctrl", dsi1, 1)) ||
	    (ret = node_free(MDSS_NODE "/phy@ae94400", "qcom,sm8450-dsi-phy-5nm", phy0, 3)) ||
	    (ret = node_free(MDSS_NODE "/phy@ae96400", "qcom,sm8450-dsi-phy-5nm", phy1, 3)))
		return ret;

	/* DISPCC: present, unbound, locked against a probe for the whole attempt. */
	np = of_parse_phandle(dev->of_node, "samsung,observed-dispcc", 0);
	expected = of_find_node_by_path("/soc@0/clock-controller@af00000");
	ret = np && np == expected && of_device_is_compatible(np, "qcom,sm8450-dispcc") ?
		0 : G0Q_SKIP_NODE;
	of_node_put(expected);
	priv.bank = ret ? NULL : of_find_device_by_node(np);
	of_node_put(np);
	if (!priv.bank)
		return G0Q_SKIP_NODE;
	if (!device_trylock(&priv.bank->dev))
		return G0Q_SKIP_DRIVER_BOUND;
	priv.bank_locked = true;
	if (priv.bank->dev.driver)
		return G0Q_SKIP_DRIVER_BOUND;
	res = platform_get_resource(priv.bank, IORESOURCE_MEM, 0);
	if (!res || res->start != G0Q_DISPCC || resource_size(res) != G0Q_DISPCC_SIZE)
		return G0Q_SKIP_NODE;
	return 0;
}

/* The MDSS parent interrupt (GIC SPI) must have no handler for this polling owner. */
static bool mdss_irq_unhandled(void)
{
	struct device_node *np = of_find_node_by_path(MDSS_NODE);
	struct of_phandle_args args;
	struct irq_domain *domain;
	unsigned int virq;
	bool ok = false;

	if (np && !of_irq_parse_one(np, 0, &args)) {
		if (args.args_count == 3 && args.args[0] == 0 &&
		    of_device_is_compatible(args.np, "arm,gic-v3")) {
			domain = irq_find_host(args.np);
			virq = domain ? irq_find_mapping(domain, args.args[1] + 32) : 0;
			ok = !virq || !irq_has_action(virq);
		}
		of_node_put(args.np);
	}
	of_node_put(np);
	return ok;
}

static int off_lease(struct g0q_off_ctx *c)
{
	struct device *dev = &priv.pdev->dev;
	struct device_node *node;
	struct platform_device *gcc;
	int ret;

	/* MMCX at NOM (overlay required-opps): the highest corner any DPU or
	 * DSI0 OPP-table rate requires (DPU 500 MHz, DSI byte 358 MHz). */
	ret = devm_pm_runtime_enable(dev);
	if (!ret)
		ret = pm_runtime_resume_and_get(dev);
	if (ret < 0) {
		c->rc = ret;
		return G0Q_SKIP_POWER;
	}
	c->words[W_FLAGS] |= G0Q_F_LEASE_KEPT;
	priv.cfg = of_icc_get(dev, "cpu-cfg");
	if (IS_ERR_OR_NULL(priv.cfg)) {
		c->rc = priv.cfg ? PTR_ERR(priv.cfg) : -ENODEV;
		g0q_set(c, W_ICC_RC, (u32)c->rc);
		priv.cfg = NULL;
		return G0Q_SKIP_ICC;
	}
	/* The commit return of the RPMh BCM vote is not visible here. */
	ret = icc_set_bw(priv.cfg, 0, MDSS_ICC_PEAK_KBPS);
	g0q_set(c, W_ICC_RC, (u32)ret);
	if (ret) {
		c->rc = ret;
		return G0Q_SKIP_ICC;
	}
	node = of_find_node_by_path(GCC_NODE);
	gcc = node && of_device_is_compatible(node, "qcom,gcc-sm8450") ?
		of_find_device_by_node(node) : NULL;
	of_node_put(node);
	ret = G0Q_SKIP_GCC;
	if (gcc) {
		if (device_trylock(&gcc->dev)) {
			if (gcc->dev.driver && !strcmp(gcc->dev.driver->name, "gcc-sm8450"))
				ret = 0;
			device_unlock(&gcc->dev);
		}
		platform_device_put(gcc);
	}
	if (ret)
		return ret;
	return mdss_irq_unhandled() ? 0 : G0Q_SKIP_IRQ;
}

static int off_map(struct g0q_off_ctx *c)
{
	static const u32 used[][2] = {
		{ 0x0ae16000, 0x6000 },	/* CTL0..5 INTF_ACTIVE */
		{ 0x0ae36000, 0x1000 },	/* INTF1 */
		{ G0Q_DSI0, 0x400 },
		{ G0Q_PHY, 0x40 },	/* CMN PLL_CNTRL */
		{ G0Q_PLL, 0x1b4 },	/* COMMON_STATUS_ONE */
	};
	struct resource *res = platform_get_resource(priv.bank, IORESOURCE_MEM, 0);
	unsigned int i;

	priv.win[0].base = devm_ioremap_resource(&priv.pdev->dev, res);
	if (IS_ERR(priv.win[0].base)) {
		c->rc = PTR_ERR(priv.win[0].base);
		priv.win[0].base = NULL;
		return G0Q_SKIP_MAP;
	}
	priv.win[0].pa = G0Q_DISPCC;
	priv.win[0].size = G0Q_DISPCC_SIZE;
	for (i = 0; i < ARRAY_SIZE(used); i++) {
		priv.win[i + 1].pa = used[i][0];
		priv.win[i + 1].size = used[i][1];
		priv.win[i + 1].base = ioremap(used[i][0], used[i][1]);
		if (!priv.win[i + 1].base) {
			c->rc = -ENOMEM;
			return G0Q_SKIP_MAP;
		}
	}
	return 0;
}

/* Unmapping and unlocking touch no hardware. PM and ICC references stay. */
static void off_finish(struct g0q_off_ctx *c)
{
	unsigned int i;

	for (i = 1; i < ARRAY_SIZE(priv.win); i++)
		if (priv.win[i].base)
			iounmap(priv.win[i].base);
	for (i = 0; i < ARRAY_SIZE(priv.win); i++)
		priv.win[i].base = NULL;
	if (priv.bank_locked)
		device_unlock(&priv.bank->dev);
	priv.bank_locked = false;
	if (priv.bank)
		platform_device_put(priv.bank);
	priv.bank = NULL;
}

static const struct g0q_off_env off_env = { off_owners, off_lease, off_map, off_finish };

static int __init off_probe(struct platform_device *pdev)
{
	if (ctx.stage != G0Q_ST_OVERLAY)
		return -EALREADY;
	ctx.stage = G0Q_ST_PROBE;
	priv.pdev = pdev;
	g0q_off_run(&ctx);
	/* Stay bound whatever the outcome: the MMCX/ICC lease lives with this device. */
	return 0;
}

static const struct of_device_id off_ids[] = {
	{ .compatible = "samsung,g0q-fyg8-dsi0-panel-off" }, { }
};
static struct platform_driver off_driver = {
	.driver = { .name = "g0q-dsi0-panel-off", .of_match_table = off_ids },
};

static int __init off_init(void)
{
	struct device_node *existing;
	int id = 0, err;

	if (!of_machine_is_compatible("samsung,g0q") || !of_machine_is_compatible("qcom,sm8450"))
		return -ENODEV;
	existing = of_find_node_by_path(OFF_NODE);
	if (existing) {
		of_node_put(existing);
		return -EEXIST;
	}
	ctx.io = &off_io;
	ctx.env = &off_env;
	ctx.stage = G0Q_ST_LOADED;
	ctx.rc = of_overlay_fdt_apply(off_dtbo, sizeof(off_dtbo), &id, NULL);
	if (ctx.rc) {
		ctx.outcome = G0Q_SKIP_NODE;
		goto drop;
	}
	ctx.stage = G0Q_ST_OVERLAY;
	/* Synchronous one-shot. The platform core disallows deferred reprobe. */
	err = platform_driver_probe(&off_driver, off_probe);
	if (!err && ctx.stage > G0Q_ST_OVERLAY)
		return 0; /* bound for the boot lifetime; overlay and lease stay */
	if (!err)
		platform_driver_unregister(&off_driver);
	ctx.outcome = G0Q_SKIP_NODE;
	ctx.rc = err ? err : -ENODEV;
drop:
	/* Nothing was acquired: the overlay node never bound. */
	if (id > 0 && of_overlay_remove(&id))
		ctx.rc = -EBUSY;
	return 0;
}
module_init(off_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("One FYG8 g0q reset-free DSI0 panel-off attempt");

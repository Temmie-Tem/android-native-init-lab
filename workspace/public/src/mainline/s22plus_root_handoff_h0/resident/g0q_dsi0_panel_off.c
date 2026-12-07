// SPDX-License-Identifier: GPL-2.0-only
/*
 * One post-service FYG8 g0q DSI0 panel-off attempt on the inherited, reset-free
 * bootloader link. Successor to g0q_oled_supply_probe: same overlay pattern and
 * coordinator slot. The power and interconnect references are kept for the
 * boot lifetime; the module has no exit and cannot be unloaded.
 */
#include <linux/clk.h>
#include <linux/clk-provider.h>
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
#include <linux/regmap.h>
#include "g0q_dsi0_panel_off.h"
#include "g0q_dsi0_panel_off_overlay.h"

#define OFF_NODE "/g0q-dsi0-panel-off"
#define GCC_NODE "/soc@0/clock-controller@100000"
#define MDSS_NODE "/soc@0/display-subsystem@ae00000"
#define DISPCC_NODE "/soc@0/clock-controller@af00000"
/* msm_mdss.c 244 votes reg_bus_bw on "cpu-cfg"; 515-516/553: 74000 for sm8450. */
#define MDSS_ICC_PEAK_KBPS 74000
/* gcc-sm8450.c: GCC_DISP_AHB_CLK is forced on at probe (3465) and has no clk
 * handle; GCC_DISP_HF_AXI_CLK 0x3700c (1465-1478); GCC_DISPLAY_BCR (3318). */
#define GCC_DISP_AHB_CBCR 0x37004
#define GCC_DISP_HF_AXI_CBCR 0x3700c
#define GCC_DISPLAY_BCR 0x37000

struct off_window {
	u32 pa, size;
	void __iomem *base;
};

static struct off_priv {
	struct platform_device *pdev, *bank, *gcc;
	bool bank_locked, gcc_locked, dispcc_claimed;
	struct icc_path *cfg;
	struct regmap *gcc_map;
	struct clk *hf_axi;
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

/* GCC words through the bound GCC driver's own regmap (no mapping of ours),
 * held under its device lock for the attempt; HF AXI also via the clk
 * framework. Neither prepares, enables nor changes anything. */
static int off_upstream(struct g0q_off_ctx *c, u32 *ahb, u32 *hf_axi, u32 *bcr, bool *axi_fw)
{
	unsigned int v[3];
	int ret;

	if (!priv.gcc_map || !priv.hf_axi)
		return -ENODEV;
	ret = regmap_read(priv.gcc_map, GCC_DISP_AHB_CBCR, &v[0]);
	if (!ret)
		ret = regmap_read(priv.gcc_map, GCC_DISP_HF_AXI_CBCR, &v[1]);
	if (!ret)
		ret = regmap_read(priv.gcc_map, GCC_DISPLAY_BCR, &v[2]);
	if (ret)
		return ret;
	*ahb = v[0];
	*hf_axi = v[1];
	*bcr = v[2];
	*axi_fw = __clk_is_enabled(priv.hf_axi);
	return 0;
}

static const struct g0q_off_io off_io = { off_rd, off_wr, off_upstream };

static bool reg_is(struct device_node *np, int index, u32 start, u32 size)
{
	struct resource r;

	return !of_address_to_resource(np, index, &r) && r.start == start &&
	       resource_size(&r) == size;
}

/*
 * Expected live OF identity. The node or its parent must be disabled, so
 * of_platform never populates it and no driver can bind later (candidate DTB:
 * MDSS, DSI0/1 and PHY0/1 disabled, DPU a child of the disabled MDSS). Any
 * platform device that exists anyway is checked under its device lock.
 */
static int node_free(const char *path, const char *compat, const u32 (*regs)[2],
		     unsigned int nregs)
{
	struct device_node *np = of_find_node_by_path(path), *parent = NULL;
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
	parent = of_get_parent(np);
	if (of_device_is_available(np) && parent && of_device_is_available(parent)) {
		ret = G0Q_SKIP_NODE;
		goto out;
	}
	pdev = of_find_device_by_node(np);
	if (pdev) {
		if (!device_trylock(&pdev->dev)) {
			ret = G0Q_SKIP_DRIVER_BOUND;
		} else {
			if (pdev->dev.driver)
				ret = G0Q_SKIP_DRIVER_BOUND;
			device_unlock(&pdev->dev);
		}
		platform_device_put(pdev);
	}
out:
	of_node_put(parent);
	of_node_put(np);
	return ret;
}

/* A phandle property of the panel-off node naming exactly the node at path. */
static struct platform_device *observed(struct device *dev, const char *prop,
					const char *path, const char *compat)
{
	struct device_node *np = of_parse_phandle(dev->of_node, prop, 0);
	struct device_node *expected = of_find_node_by_path(path);
	struct platform_device *pdev = NULL;

	if (np && np == expected && of_device_is_compatible(np, compat))
		pdev = of_find_device_by_node(np);
	of_node_put(expected);
	of_node_put(np);
	return pdev;
}

static int off_owners(struct g0q_off_ctx *c)
{
	static const u32 mdss[][2] = { { 0x0ae00000, 0x1000 } };
	static const u32 dpu[][2] = { { 0x0ae01000, 0x8f000 }, { G0Q_VBIF, 0x3000 } };
	static const u32 dsi0[][2] = { { 0x0ae94000, 0x400 } };
	static const u32 dsi1[][2] = { { 0x0ae96000, 0x400 } };
	static const u32 phy0[][2] = { { 0x0ae94400, 0x200 }, { 0x0ae94600, 0x280 },
				       { 0x0ae94900, 0x260 } };
	static const u32 phy1[][2] = { { 0x0ae96400, 0x200 }, { 0x0ae96600, 0x280 },
				       { 0x0ae96900, 0x260 } };
	struct device *dev = &priv.pdev->dev;
	struct resource *res;
	int ret;

	if (!dev->pm_domain || !of_node_name_eq(dev->of_node, "g0q-dsi0-panel-off"))
		return G0Q_SKIP_NODE;
	if ((ret = node_free(MDSS_NODE, "qcom,sm8450-mdss", mdss, 1)) ||
	    (ret = node_free(MDSS_NODE "/display-controller@ae01000", "qcom,sm8450-dpu", dpu, 2)) ||
	    (ret = node_free(MDSS_NODE "/dsi@ae94000", "qcom,sm8450-dsi-ctrl", dsi0, 1)) ||
	    (ret = node_free(MDSS_NODE "/dsi@ae96000", "qcom,sm8450-dsi-ctrl", dsi1, 1)) ||
	    (ret = node_free(MDSS_NODE "/phy@ae94400", "qcom,sm8450-dsi-phy-5nm", phy0, 3)) ||
	    (ret = node_free(MDSS_NODE "/phy@ae96400", "qcom,sm8450-dsi-phy-5nm", phy1, 3)))
		return ret;

	/* DISPCC: present, unbound, locked against a probe for the whole attempt. */
	priv.bank = observed(dev, "samsung,observed-dispcc", DISPCC_NODE, "qcom,sm8450-dispcc");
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
	/* GCC bound and locked (no unbind, regmap stays valid) for the attempt. */
	priv.gcc = observed(dev, "samsung,observed-gcc", GCC_NODE, "qcom,gcc-sm8450");
	if (!priv.gcc || !device_trylock(&priv.gcc->dev))
		return G0Q_SKIP_GCC;
	priv.gcc_locked = true;
	if (!priv.gcc->dev.driver || strcmp(priv.gcc->dev.driver->name, "gcc-sm8450"))
		return G0Q_SKIP_GCC;
	priv.gcc_map = dev_get_regmap(&priv.gcc->dev, NULL);
	/* A handle only: never prepared, enabled or rate-changed. */
	priv.hf_axi = of_clk_get_by_name(dev->of_node, "hf-axi");
	if (IS_ERR(priv.hf_axi)) {
		priv.hf_axi = NULL;
		return G0Q_SKIP_GCC;
	}
	if (!priv.gcc_map)
		return G0Q_SKIP_GCC;
	return mdss_irq_unhandled() ? 0 : G0Q_SKIP_IRQ;
}

static int off_map(struct g0q_off_ctx *c)
{
	static const u32 used[][2] = {
		{ 0x0ae16000, 0x6000 },	/* CTL0..5 STATUS, INTF_ACTIVE */
		{ 0x0ae36000, 0x1000 },	/* INTF1 frame/status/TE/tear/autorefresh */
		{ G0Q_DSI0, 0x400 },
		{ G0Q_PHY, 0x40 },	/* CMN PLL_CNTRL */
		{ G0Q_PLL, 0x1b4 },	/* COMMON_STATUS_ONE */
	};
	unsigned int i;

	/* DISPCC: reserved and mapped for this attempt only, released at finish. */
	if (!request_mem_region_exclusive(G0Q_DISPCC, G0Q_DISPCC_SIZE, "g0q-dsi0-panel-off")) {
		c->rc = -EBUSY;
		return G0Q_SKIP_MAP;
	}
	priv.dispcc_claimed = true;
	priv.win[0].base = ioremap(G0Q_DISPCC, G0Q_DISPCC_SIZE);
	if (!priv.win[0].base) {
		c->rc = -ENOMEM;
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

/* Unmapping and unlocking touch no hardware. PM and ICC references stay;
 * the DISPCC reservation, the GCC/DISPCC locks and the clk handle do not. */
static void off_finish(struct g0q_off_ctx *c)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(priv.win); i++) {
		if (priv.win[i].base)
			iounmap(priv.win[i].base);
		priv.win[i].base = NULL;
	}
	if (priv.dispcc_claimed)
		release_mem_region(G0Q_DISPCC, G0Q_DISPCC_SIZE);
	priv.dispcc_claimed = false;
	if (priv.hf_axi)
		clk_put(priv.hf_axi);
	priv.hf_axi = NULL;
	priv.gcc_map = NULL;
	if (priv.gcc_locked)
		device_unlock(&priv.gcc->dev);
	priv.gcc_locked = false;
	if (priv.gcc)
		platform_device_put(priv.gcc);
	priv.gcc = NULL;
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

// SPDX-License-Identifier: GPL-2.0-only
/* Included by pcie-qcom.c only in the 7.2.11 y2q ID experiment. */
#include <linux/pinctrl/consumer.h>

static bool y2q_attempted, y2q_done;
static char y2q_trace[384];
static unsigned int y2q_used;

/* Only the RC0 probe writes. Publish an immutable terminal line to PID 1. */
static void y2q_note(const char *stage, int rc)
{
	pr_info("Y2Q_RC0 %s=%d\n", stage, rc);
	y2q_used += scnprintf(y2q_trace + y2q_used, sizeof(y2q_trace) - y2q_used,
			      " %s=%d", stage, rc);
}

static int y2q_get(char *buf, const struct kernel_param *kp)
{
	if (!smp_load_acquire(&y2q_done))
		return sysfs_emit(buf, "pending\n");
	return sysfs_emit(buf, "Y2Q_RC0%s\n", y2q_trace);
}

static const struct kernel_param_ops y2q_ops = { .get = y2q_get };
module_param_cb(y2q_result, &y2q_ops, NULL, 0444);

static int y2q_read_id(struct dw_pcie *pci, void __iomem *cfg, ktime_t end)
{
	struct dw_pcie_ob_atu_cfg atu = {
		.type = PCIE_TLP_TYPE_CFG0_RDWR,
		.parent_bus_addr = 0x60100000,
		.pci_addr = PCIE_ATU_BUS(1), /* 01:00.0 */
		.size = SZ_1M,
	};
	u32 id;
	u16 status;
	u8 cap;
	int ret;

	if (ktime_compare(ktime_get_boottime(), end) >= 0)
		return -ETIMEDOUT;
	ret = dw_pcie_start_link(pci);
	y2q_note("ltssm", ret);
	if (ret)
		return ret;
	ret = dw_pcie_wait_for_link(pci);
	y2q_note("link", ret);
	if (ret)
		return ret;

	cap = dw_pcie_find_capability(pci, PCI_CAP_ID_EXP);
	if (!cap)
		return -ENOLINK;
	status = dw_pcie_readw_dbi(pci, cap + PCI_EXP_LNKSTA);
	y2q_note("gen", FIELD_GET(PCI_EXP_LNKSTA_CLS, status));
	y2q_note("width", FIELD_GET(PCI_EXP_LNKSTA_NLW, status));
	if (!(status & PCI_EXP_LNKSTA_DLLLA) ||
	    FIELD_GET(PCI_EXP_LNKSTA_CLS, status) != 1 ||
	    FIELD_GET(PCI_EXP_LNKSTA_NLW, status) != 1)
		return -ENOLINK;

	ret = dw_pcie_prog_outbound_atu(pci, &atu);
	y2q_note("cfg0", ret);
	if (!ret) {
		if (ktime_compare(ktime_get_boottime(), end) >= 0)
			ret = -ETIMEDOUT;
		else if (!dw_pcie_link_up(pci))
			ret = -ENOLINK;
		else {
			/* The sole endpoint access. No BAR sizing, retries or writes. */
			id = readl(cfg + PCI_VENDOR_ID);
			y2q_note("vendor", id & 0xffff);
			y2q_note("device", id >> 16);
			if (!id || id == U32_MAX)
				ret = -EIO;
			else if (id != 0x447514e4)
				ret = -ENODEV;
		}
	}
	dw_pcie_disable_atu(pci, PCIE_ATU_REGION_DIR_OB, 0);
	return ret;
}

static int y2q_rc0(struct qcom_pcie *pcie)
{
	struct dw_pcie *pci = pcie->pci;
	struct device *dev = pci->dev;
	struct qcom_pcie_port *port;
	struct pinctrl *pins;
	struct pinctrl_state *sleep;
	struct regulator *wl;
	struct resource *res;
	void __iomem *cfg;
	ktime_t end;
	int ret, off;
	unsigned int i;

	if (!pcie->reset || !gpiod_is_active_low(pcie->reset) ||
	    !list_is_singular(&pcie->ports))
		return -EINVAL;
	port = list_first_entry(&pcie->ports, struct qcom_pcie_port, list);
	if (!port->phy)
		return -ENODEV;

	ret = dw_pcie_get_resources(pci);
	if (ret)
		return ret;
	res = platform_get_resource_byname(to_platform_device(dev), IORESOURCE_MEM, "config");
	if (!res || res->start != 0x60100000 || resource_size(res) != SZ_1M ||
	    pci->dbi_phys_addr != 0x60000000 || pci->atu_phys_addr != 0x60001000 ||
	    pci->max_link_speed != 1 || pci->num_lanes != 1)
		return -EINVAL;
	cfg = devm_pci_remap_cfg_resource(dev, res);
	if (IS_ERR(cfg))
		return PTR_ERR(cfg);
	pins = devm_pinctrl_get(dev);
	if (IS_ERR(pins))
		return PTR_ERR(pins);
	sleep = pinctrl_lookup_state(pins, PINCTRL_STATE_SLEEP);
	if (IS_ERR(sleep))
		return PTR_ERR(sleep);
	wl = devm_regulator_get_optional(dev, "wlan-enable");
	if (IS_ERR(wl))
		return PTR_ERR(wl);

	/* One powered attempt on a single platform device, even on deferral. */
	if (ktime_get_boottime_seconds() >= 20)
		return -ETIMEDOUT;
	y2q_attempted = true;
	end = ktime_add_ms(ktime_get_boottime(), 3000);
	y2q_note("resources", 0);
	qcom_pcie_perst_assert(pcie);
	ret = gpiod_get_value_cansleep(pcie->reset);
	ret = ret < 0 ? ret : ret == 1 ? 0 : -EIO;
	y2q_note("assert", ret);
	if (ret)
		return ret;

	/* The fixed regulator includes the IYC2 200 ms stabilization delay. */
	ret = regulator_enable(wl);
	y2q_note("wlan", ret);
	if (ret)
		goto restore_pins;
	ret = pcie->cfg->ops->init(pcie);
	y2q_note("clocks", ret);
	if (ret)
		goto disable_wlan;
	ret = qcom_pcie_phy_power_on(pcie);
	y2q_note("phy", ret);
	if (ret)
		goto deinit;
	ret = pcie->cfg->ops->post_init(pcie);
	if (!ret)
		ret = pcie->cfg->ops->config_sid(pcie);
	y2q_note("host", ret);
	if (ret)
		goto reset;

	/* Set up only the root port. Never publish a bus or enable DMA. */
	dw_pcie_version_detect(pci);
	dw_pcie_iatu_detect(pci);
	for (i = 0; i < pci->num_ib_windows; i++)
		dw_pcie_disable_atu(pci, PCIE_ATU_REGION_DIR_IB, i);
	for (i = 0; i < pci->num_ob_windows; i++)
		dw_pcie_disable_atu(pci, PCIE_ATU_REGION_DIR_OB, i);
	dw_pcie_dbi_ro_wr_en(pci);
	dw_pcie_setup(pci);
	dw_pcie_writel_dbi(pci, PCI_PRIMARY_BUS, 0x00010100);
	dw_pcie_writew_dbi(pci, PCI_COMMAND, 0);
	dw_pcie_dbi_ro_wr_dis(pci);
	ret = (!pci->num_ob_windows || dw_pcie_readw_dbi(pci, PCI_COMMAND)) ? -EIO : 0;
	y2q_note("root", ret);
	if (ret)
		goto reset;

	qcom_pcie_perst_deassert(pcie);
	ret = gpiod_get_value_cansleep(pcie->reset);
	ret = ret > 0 ? -EIO : ret;
	y2q_note("release", ret);
	if (!ret)
		ret = y2q_read_id(pci, cfg, end);
	y2q_note("id", ret);
reset:
	qcom_pcie_perst_assert(pcie);
	off = gpiod_get_value_cansleep(pcie->reset);
	off = off < 0 ? off : off == 1 ? 0 : -EIO;
	y2q_note("reset", off);
	ret = ret ?: off;
	off = phy_power_off(port->phy);
	y2q_note("phy_off", off);
	ret = ret ?: off;
deinit:
	pcie->cfg->ops->deinit(pcie);
disable_wlan:
	off = regulator_disable(wl);
	y2q_note("wlan_off", off);
	ret = ret ?: off;
restore_pins:
	off = pinctrl_select_state(pins, sleep);
	y2q_note("sleep", off);
	return ret ?: off;
}

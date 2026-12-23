// SPDX-License-Identifier: GPL-2.0-only
/* The RC platform probe reserves the device. Never wait for a login or a
 * firmware callback under the device lock. Only root's fixed broker may write. */
#include "steps.inc"
#include "../../pci.h"
extern int y2q_radio_state(bool stop);
extern int y2q_reprobe(struct pci_dev *pdev);
extern int y2q_switch_level(struct regulator *reg);

static unsigned int attempts;
static struct pci_dev *cold_ep;

static struct qcom_pcie *station;
static struct regulator *wl;
static bool powered;
static int station_error;

bool y2q_sid_ok(struct pci_dev *ep);
bool y2q_sid_ok(struct pci_dev *ep)
{
	struct qcom_pcie *rc = READ_ONCE(station);
	u16 link;
	struct pci_dev *rp = pci_upstream_bridge(ep);

	return rc && rp && rp->devfn == 0 && pci_is_root_bus(rp->bus) &&
		pci_find_host_bridge(ep->bus)->dev.parent == rc->pci->dev &&
		!pcie_capability_read_word(rp, PCI_EXP_LNKSTA, &link) &&
		(link & PCI_EXP_LNKSTA_DLLLA) &&
		FIELD_GET(PCI_EXP_LNKSTA_CLS, link) == 1 &&
		FIELD_GET(PCI_EXP_LNKSTA_NLW, link) == 1 &&
		!(readl(rc->parf + PARF_BDF_TO_SID_CFG) & BDF_TO_SID_BYPASS) &&
		readl(rc->parf + PARF_BDF_TO_SID_TABLE_N + 4 * 0x15) ==
			(0x100 << 16 | 1 << 8);
}

static int station_down(struct qcom_pcie *rc)
{
	struct qcom_pcie_port *port = list_first_entry(&rc->ports, struct qcom_pcie_port, list);
	int err;

	qcom_pcie_perst_assert(rc);
	if (gpiod_get_value_cansleep(rc->reset) != 1)
		return -EIO;
	err = phy_power_off(port->phy);
	if (err || y2q_cleanup)
		return err ?: y2q_cleanup;
	rc->cfg->ops->deinit(rc);
	if (y2q_cleanup)
		return y2q_cleanup;
	err = regulator_disable(wl);
	if (err || regulator_is_enabled(wl) != 0 || y2q_switch_level(wl) != 0)
		return err ?: -EIO;
	powered = false;
	return pinctrl_pm_select_sleep_state(rc->pci->dev);
}

static int station_up(struct dw_pcie_rp *pp)
{
	struct qcom_pcie *rc = to_qcom_pcie(to_dw_pcie_from_pp(pp));
	struct device *dev = rc->pci->dev;
	int ret;

	if (!rc->reset || !gpiod_is_active_low(rc->reset) ||
	    !list_is_singular(&rc->ports) || rc->pci->max_link_speed != 1 ||
	    rc->pci->num_lanes != 1)
		return -EINVAL;
	if (!wl)
		wl = devm_regulator_get_optional(dev, "wlan-enable");
	if (IS_ERR(wl))
		return PTR_ERR(wl);
	qcom_pcie_perst_assert(rc);
	if (gpiod_get_value_cansleep(rc->reset) != 1 || y2q_expired())
		return -EIO;
	ret = regulator_enable(wl);
	if (ret)
		return ret;
	if (y2q_switch_level(wl) != 1) {
		ret = -EIO;
		goto disable;
	}
	ret = rc->cfg->ops->init(rc);
	if (ret)
		goto disable;
	ret = qcom_pcie_phy_power_on(rc);
	if (ret)
		goto deinit;
	powered = true;
	ret = rc->cfg->ops->post_init(rc);
	if (!ret)
		ret = rc->cfg->ops->config_sid(rc);
	if (ret || y2q_expired()) {
		y2q_note("down", station_down(rc));
		return ret ?: -ETIMEDOUT;
	}
	qcom_pcie_clear_aspm_l0s(rc->pci);
	dw_pcie_remove_capability(rc->pci, PCI_CAP_ID_MSIX);
	dw_pcie_remove_ext_capability(rc->pci, PCI_EXT_CAP_ID_DPC);
	qcom_pcie_perst_deassert(rc);
	if (gpiod_get_value_cansleep(rc->reset) != 0) {
		y2q_note("down", station_down(rc));
		return -EIO;
	}
	return 0;
deinit:
	rc->cfg->ops->deinit(rc);
disable:
	y2q_note("wlan_off", regulator_disable(wl));
	return ret;
}

static void station_abort(struct dw_pcie_rp *pp)
{
	/* Host init failed. Never drop power under a possible DMA owner. */
	if (powered && !pp->bridge->bus)
		y2q_note("down", station_down(station));
}

/* INTx only. Never install chained handlers that read powered-down DBI. */
static int station_no_msi(struct dw_pcie_rp *pp)
{
	return 0;
}

static const struct dw_pcie_host_ops station_ops = {
	.msi_init = station_no_msi,
	.init = station_up,
	.deinit = station_abort,
};

static int station_start(void)
{
	struct device_node *np = of_find_node_with_property(NULL, "samsung,y2q-station");
	struct platform_device *rc;
	int ret;

	if (!np)
		return -ENODEV;
	ret = y2q_supplier(np, "wlan-enable-supply", "regulator-fixed");
	y2q_note("wl_bind", ret);
	if (!ret) {
		ret = y2q_supplier(np, "phys", "qcom,sm8250-qmp-gen3x1-pcie-phy");
		y2q_note("qmp", ret);
	}
	rc = of_find_device_by_node(np);
	of_node_put(np);
	if (!ret)
		ret = y2q_bind(rc);
	if (!ret)
		ret = y2q_run_bound(rc);
	platform_device_put(rc);
	return ret;
}

/* pci_save_state ignores config read errors. Never replay a failed read,
 * a mastering command or stale BARs on a newly powered endpoint. */
static bool station_config_ok(struct pci_dev *ep)
{
	u32 v, *saved = ep->saved_config_space;
	unsigned int i;

	if (saved[0] != (ep->device << 16 | ep->vendor) ||
	    saved[PCI_COMMAND / 4] & PCI_COMMAND_MASTER ||
	    pci_read_config_dword(ep, PCI_COMMAND, &v) ||
	    (u16)v != (u16)saved[PCI_COMMAND / 4])
		return false;
	for (i = PCI_BASE_ADDRESS_0; i <= PCI_BASE_ADDRESS_5; i += 4)
		if (pci_read_config_dword(ep, i, &v) || v == ~0U || v != saved[i / 4])
			return false;
	return true;
}

static int station_stop(bool retry)
{
	struct qcom_pcie_port *port;
	int ret = y2q_radio_state(true);

	if (ret)
		return ret;
	if (retry) {
		struct pci_dev *rp;

		cold_ep = pci_get_domain_bus_and_slot(0, 1, 0);
		if (!cold_ep || !y2q_sid_ok(cold_ep))
			return -ENODEV;
		rp = pci_upstream_bridge(cold_ep);
		/* Fence userspace config reads while the fabric is clock-gated.
		 * The two devices and their IOMMU group remain registered. */
		if (!pci_cfg_access_trylock(cold_ep) || !pci_cfg_access_trylock(rp) ||
		    pci_save_state(cold_ep) || !station_config_ok(cold_ep) ||
		    pci_save_state(rp) || rp->saved_config_space[0] != (rp->device << 16 | rp->vendor))
			return -EBUSY;
	} else {
		pci_walk_bus(station->pci->pp.bridge->bus, pci_dev_set_disconnected, NULL);
	}
	ret = station_down(station);
	if (ret)
		return ret;
	port = list_first_entry(&station->ports, struct qcom_pcie_port, list);
	ret = phy_exit(port->phy);
	if (!ret)
		ret = pm_runtime_put_sync(station->pci->dev);
	return ret < 0 ? ret : 0;
}

static int station_again(void)
{
	struct dw_pcie *pci = station->pci;
	struct device *dev = pci->dev;
	struct qcom_pcie_port *port;
	struct pci_dev *rp = pci_upstream_bridge(cold_ep);
	int ret;
	u32 id;

	/* Full enable sequence with the existing bus topology. Never create
	 * a second host bridge or restore an endpoint command with BME set. */
	msleep(250);
	if (y2q_expired() || gpiod_get_value_cansleep(station->reset) != 1 ||
	    y2q_switch_level(wl) != 0)
		return -EIO;
	ret = pm_runtime_resume_and_get(dev);
	if (ret < 0)
		return ret;
	port = list_first_entry(&station->ports, struct qcom_pcie_port, list);
	ret = pinctrl_pm_select_default_state(dev);
	if (!ret)
		ret = phy_init(port->phy);
	if (!ret)
		ret = station_up(&pci->pp);
	if (!ret)
		ret = dw_pcie_setup_rc(&pci->pp);
	if (!ret)
		ret = dw_pcie_start_link(pci);
	if (!ret)
		ret = dw_pcie_wait_for_link(pci);
	if (ret || !dw_pcie_link_up(pci) || y2q_expired())
		return ret ?: -ENOLINK;
	pci_restore_state(rp);
	if (!y2q_sid_ok(cold_ep) ||
	    pci_read_config_dword(cold_ep, PCI_VENDOR_ID, &id) ||
	    id != (cold_ep->device << 16 | cold_ep->vendor))
		return -ENODEV;
	pci_restore_state(cold_ep);
	if (!station_config_ok(cold_ep))
		return -EIO;
	pci_cfg_access_unlock(rp);
	pci_cfg_access_unlock(cold_ep);
	ret = y2q_reprobe(cold_ep);
	pci_dev_put(cold_ep);
	cold_ep = NULL;
	return ret;
}

bool y2q_station_spent(void);
bool y2q_station_spent(void)
{
	return atomic_read_acquire(&y2q_phase) != Y_IDLE;
}

static ssize_t station_show(struct kobject *k, struct kobj_attribute *attr, char *buf)
{
	int phase = atomic_read_acquire(&y2q_phase);

	return sysfs_emit(buf, "%d\n", phase == Y_READY ? y2q_radio_state(false) :
			  phase == Y_CLOSING ? 1 : phase == Y_DONE ? station_error : -EINPROGRESS);
}

static ssize_t station_store(struct kobject *k, struct kobj_attribute *attr,
			     const char *buf, size_t count)
{
	bool stop = sysfs_streq(buf, "off");
	bool retry = false;
	int from = stop ? Y_READY : attempts ? Y_CLOSING : Y_IDLE;
	int ret;

	if (!uid_eq(current_euid(), GLOBAL_ROOT_UID) ||
	    (!stop && !sysfs_streq(buf, "attach")))
		return -EPERM;
	if (ktime_get_boottime_seconds() >= (stop ? 500 : 400))
		return -ETIMEDOUT;
	if (atomic_cmpxchg(&y2q_phase, from, Y_TRAIN) != from)
		return -EALREADY;
	y2q_end = ktime_add_ms(ktime_get_boottime(), 5000);
	WRITE_ONCE(y2q_owner, current);
	if (stop) {
		/* A negative result alone is never proof of a clean stop. */
		retry = attempts == 1 && y2q_radio_state(false) < 0;
		ret = station_stop(retry);
	} else {
		attempts++;
		ret = attempts == 1 ? station_start() : station_again();
	}
	pr_info("brcmfmac: Y2Q step=%s errno=%d len=0 word=masked attempt=%u retry=%u\n",
		stop ? "off" : "host", ret, attempts, stop && !ret && retry);
	WRITE_ONCE(y2q_owner, NULL);
	pr_info("Y2Q station %s=%d\n", stop ? "off" : "attach", ret);
	station_error = ret;
	atomic_set_release(&y2q_phase, ret ? Y_DONE : !stop ? Y_READY :
			   retry ? Y_CLOSING : Y_DONE);
	return ret ?: count;
}

static struct kobj_attribute station_attr = __ATTR(y2q_station, 0600, station_show, station_store);
#include "temp.inc"
static int __init station_control(void)
{
	if (of_machine_is_compatible("samsung,y2q") && sysfs_create_file(kernel_kobj, &temp_attr.attr))
		return -EINVAL;
	return of_machine_is_compatible("samsung,y2q") ?
		sysfs_create_file(kernel_kobj, &station_attr.attr) : 0;
}
late_initcall(station_control);

// SPDX-License-Identifier: GPL-2.0-only
/* VM only. Substitute device operations, retain the one-shot worker,
 * admission, status checks, deadline, unwind and PID 1 from the payload. */
#define trial(flag) of_property_present(of_root, "lab," flag)
static int level, asserts;
static int vm_step(const char *op, int rc)
{
	pr_info("RC_FIX %s\n", op);
	return rc;
}

static int vm_wait(void)
{
	vm_step("wait", 0);
	if (trial("worker-hang"))
		for (;;)
			schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
	if (trial("late-link"))
		msleep(3200);
	return trial("no-link") ? -ETIMEDOUT : 0;
}

static u16 vm_status(void)
{
	return PCI_EXP_LNKSTA_DLLLA |
		FIELD_PREP(PCI_EXP_LNKSTA_CLS, trial("gen2") ? 2 : 1) |
		FIELD_PREP(PCI_EXP_LNKSTA_NLW, trial("wide") ? 2 : 1);
}

static u32 vm_id(void)
{
	vm_step("read", 0);
	if (trial("wrong")) return 0x447614e4;
	if (trial("ones")) return U32_MAX;
	return trial("zero") ? 0 : 0x447514e4;
}

static int vm_ok(struct qcom_pcie *pcie) { return 0; }
static int vm_init(struct qcom_pcie *pcie) { return vm_step("init", 0); }
static void vm_deinit(struct qcom_pcie *pcie)
{
	vm_step("deinit", 0);
	y2q_release("rc_off", trial("rc-off-fail") ? -EIO : 0);
}

static int vm_phy_off(void)
{
	y2q_release("qmp_rst", trial("qmp-reset-fail") ? -EIO : 0);
	y2q_release("qmp_off", trial("qmp-off-fail") ? -EIO : 0);
	return vm_step("phy_off", 0);
}

static int vm_sid(struct qcom_pcie *pcie)
{
	return trial("sid-busy") ? -EIO : 0;
}
static const struct qcom_pcie_ops vm_ops = {
	.init = vm_init, .post_init = vm_ok, .config_sid = vm_sid, .deinit = vm_deinit,
};
static const struct qcom_pcie_cfg vm_cfg = { .ops = &vm_ops };

static int vm_reset(bool assert)
{
	level = assert;
	asserts += assert;
	return vm_step(assert ? "assert" : "release", 0);
}

static int vm_atu(struct dw_pcie_ob_atu_cfg *atu)
{
	if (atu->type != PCIE_TLP_TYPE_CFG0_RDWR ||
	    atu->pci_addr != PCIE_ATU_BUS(1) || atu->size != SZ_1M)
		return -EINVAL;
	return vm_step("cfg", trial("atu-fail") ? -EIO : 0);
}

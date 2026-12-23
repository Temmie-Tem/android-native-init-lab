// SPDX-License-Identifier: GPL-2.0-only
/* One armed worker and one bound HBA. Observe before the ISR clears IS.
 * Only the worker prints. Never take its mutex in the interrupt handler. */
static atomic_t y3_is = ATOMIC_INIT(0);
static int y3_try, y3_link_rc;
static u32 y3_link_is;
static bool y3_timeout;
extern void y2q_ufs_note(const char *fmt, ...) __printf(1,2);
extern bool y2q_permit(void);

static void y3_snapshot(struct ufs_hba *hba, const char *phase, bool powered)
{
	void __iomem *p;
	u32 ready = 0;
	u32 pa = ufshcd_readl(hba, REG_UIC_ERROR_CODE_PHY_ADAPTER_LAYER);
	u32 dl = ufshcd_readl(hba, REG_UIC_ERROR_CODE_DATA_LINK_LAYER);
	u32 net = ufshcd_readl(hba, REG_UIC_ERROR_CODE_NETWORK_LAYER);
	u32 tr = ufshcd_readl(hba, REG_UIC_ERROR_CODE_TRANSPORT_LAYER);
	u32 dme = ufshcd_readl(hba, REG_UIC_ERROR_CODE_DME);

	p = powered ? ioremap(0x1d87000, 0x1000) : NULL;
	if (p) {
		ready = readl(p+0xd80);
		pr_info("U3 a=%d %s pcs=%x start=%x pwr=%x swrst=%x txcap=%x rxcap=%x linecfg_dis=%x multi=%x\n",
			y3_try, phase, ready, readl(p+0xc00), readl(p+0xc04),
			readl(p+0xc08), readl(p+0xc74), readl(p+0xcb4),
			readl(p+0xd48), readl(p+0xde0));
		iounmap(p);
	}
	y2q_ufs_note("a=%d %s pcs=%x hcs=%x is=%x cfg1=%x usclk=%x ue_pa/dl/n/t/dme=%x/%x/%x/%x/%x\n",
		     y3_try, phase, ready, ufshcd_readl(hba, REG_CONTROLLER_STATUS),
		     ufshcd_readl(hba, REG_INTERRUPT_STATUS), ufshcd_readl(hba, 0xdc),
		     ufshcd_readl(hba, 0xc0), pa, dl, net, tr, dme);
}

static void y3_record(struct ufs_hba *hba, struct uic_command *cmd, int rc, ktime_t t)
{
	u32 is = atomic_read(&y3_is);
	s64 us = ktime_us_delta(ktime_get(), t);

	pr_info("U3 a=%d op=%x mib=%08x arg2=%x val=%x rc=%d irq_is=%x hcs=%x is=%x us=%lld\n",
		y3_try, cmd->command, cmd->argument1, cmd->argument2, cmd->argument3,
		rc, is, ufshcd_readl(hba, REG_CONTROLLER_STATUS),
		ufshcd_readl(hba, REG_INTERRUPT_STATUS), us);
	if (cmd->command == UIC_CMD_DME_LINK_STARTUP) {
		y3_link_rc = rc;
		y3_link_is = is;
		y2q_ufs_note("a=%d link_rc=%d arg2=%x irq_is=%x us=%lld\n",
			     y3_try, rc, cmd->argument2, is, us);
		/* Capture UECPA before core's normal read-to-clear on success. */
		y3_snapshot(hba, "link", true);
	}
}

static bool y3_retry(int attempt, int rc, int link_rc, u32 irq, bool timed_out)
{
	return attempt == 1 && rc == 1 && link_rc == 1 && !timed_out &&
	       (irq & UIC_COMMAND_COMPL) &&
	       !(irq & ~(UIC_COMMAND_COMPL | UIC_ERROR | UIC_LINK_STARTUP));
}

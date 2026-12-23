/* No UTP list is installed until this entire function returns success. */
static int y3_startup(struct ufs_hba *hba)
{
	static const u16 local[] = {
		PA_LOCALVERINFO, PA_AVAILTXDATALANES, PA_AVAILRXDATALANES,
		PA_LOCAL_TX_LCC_ENABLE, 0xd002, 0x9007, PA_CONNECTEDTXDATALANES,
		PA_CONNECTEDRXDATALANES, PA_ACTIVETXDATALANES,
		PA_ACTIVERXDATALANES, PA_TXGEAR, PA_RXGEAR, PA_HSSERIES, PA_PWRMODE
	};
	int rc = -ETIME;
	unsigned int i;
	u32 value;

	for (y3_try = 1; y3_try <= 2; y3_try++) {
		ktime_t t = ktime_get();
		bool powered;
		if (!y2q_permit())
			return -ETIME;
		y3_link_rc = -ENODATA;
		y3_link_is = 0;
		rc = ufshcd_hba_execute_hce(hba);
		powered = !rc;
		y2q_ufs_note("a=%d bcr_phy_hce=%d hce_us=%lld\n", y3_try, rc,
			     ktime_us_delta(ktime_get(), t));
		if (!rc)
			rc = !y3_timeout && y2q_permit() ? ufshcd_link_startup(hba) : -ETIME;
		y2q_ufs_note("a=%d startup=%d total_us=%lld\n", y3_try, rc,
			     ktime_us_delta(ktime_get(), t));
		if (y3_link_rc == -ENODATA || rc != y3_link_rc)
			y3_snapshot(hba, "end", powered);
		/* Only local GET, only on a responsive command path. A diagnostic
		 * timeout ends the run. A completed unsupported GET is logged.
		 */
		if (powered && rc >= 0 && !y3_timeout) {
			for (i = 0; i < ARRAY_SIZE(local); i++) {
				int diag;

				if (!y2q_permit())
					return -ETIME;
				diag = ufshcd_dme_get(hba, UIC_ARG_MIB(local[i]), &value);
				if (diag < 0 || y3_timeout)
					return diag < 0 ? diag : -ETIMEDOUT;
			}
		}
		if (!y3_retry(y3_try, rc, y3_link_rc, y3_link_is, y3_timeout))
			return rc;
		ufshcd_writel(hba, 0, REG_INTERRUPT_ENABLE);
		ufshcd_disable_irq(hba);
		if (hba->saved_err || hba->saved_uic_err || hba->active_uic_cmd ||
		    hba->ufshcd_state != UFSHCD_STATE_RESET ||
		    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
		    ufshcd_readl(hba, REG_UTP_TASK_REQ_LIST_RUN_STOP))
			return -EBUSY;
		rc = y2q_retire(hba);
		y2q_ufs_note("retry_retire=%d\n", rc);
		if (rc)
			return rc;
		ufshcd_enable_irq(hba);
	}
	return -EIO;
}

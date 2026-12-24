// SPDX-License-Identifier: GPL-2.0-only
/* Called with both UTP lists idle. Hold the HS vote until RAM return. */
int y8_qcom_prepare(struct ufs_hba *hba);
int y8_qcom_prepare(struct ufs_hba *hba)
{
	struct ufs_qcom_host *host = ufshcd_get_variant(hba);
	const struct __ufs_qcom_bw_table *bw =
		&ufs_qcom_bw_table[MODE_HS_RB][UFS_HS_G3][UFS_LANE_2];
	struct ufs_clk_info *clk;
	int ret;

	list_for_each_entry(clk, &hba->clk_list_head, list) {
		unsigned long hz, expected;
		if (!strcmp(clk->name,"ref_clk"))
			expected = 19200000;
		else if (!strcmp(clk->name,"core_clk") || !strcmp(clk->name,"core_clk_unipro"))
			expected = 300000000;
		else
			continue;
		hz = clk_get_rate(clk->clk);
		if (hz != expected) {
			pr_info("U8 refuse check=%s measured=%lu limit=%lu\n",clk->name,hz,expected);
			return -ERANGE;
		}
	}
	ret = ufs_qcom_icc_set_bw(host, bw->mem_bw, bw->cfg_bw);
	pr_info("U8 icc mem=%u cfg=%u rc=%d limit=0\n",bw->mem_bw,bw->cfg_bw,ret);
	if (ret)
		return ret;
	ufs_qcom_dev_ref_clk_ctrl(host, true);
	return 0;
}

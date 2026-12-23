"""7.2.11 y2q controller/PHY preamble only. Never publish a SCSI host."""
import hashlib


def board(src, modify, once):
    def pin(s, sha):
        assert hashlib.sha256(s.encode()).hexdigest()==sha

    def reset(s):
        pin(s,'434e63a159118f20a49114f5b184f405739e5ba4cda4148f4e101bf6b36326e8')
        anchor = '\tregmap_update_bits(rst->regmap, map->reg, mask, assert ? mask : 0);'
        return once(s,anchor,'''	/* GCC_UFS_PHY_BCR on this specific SM8250 build. */
	if (id == 33 && map->reg == 0x77000 && mask == BIT(0)) {
		u32 status;
		int rc = regmap_update_bits(rst->regmap, map->reg, mask, assert ? mask : 0);

		if (rc)
			return rc;
		rc = regmap_read(rst->regmap, map->reg, &status);
		return rc ?: (!!(status & mask) == assert ? 0 : -EIO);
	}
'''+anchor)

    def qcom(s):
        pin(s,'daefd6f0d3616ffa5e9d031e1b2be31d77ee2464e7ba66b9a1d0e64f04fc8bfe')
        s = once(s,'if (!host->core_reset)\n\t\treturn 0;',
                 'if (!host->core_reset)\n\t\treturn -ENODEV;')
        s = once(s,'ufs_qcom_set_caps(hba);','ufs_qcom_set_caps(hba);\n\thba->caps = 0;')
        s = once(s,'ufs_qcom_set_phy_gear(host);\n\tufs_qcom_parse_gear_limits(hba);','''ufs_qcom_set_phy_gear(host);\n\tufs_qcom_parse_gear_limits(hba);
	if (host->hw_ver.major != 4 || host->phy_gear != UFS_HS_G4 ||
	    host->host_params.hs_rate != PA_HS_MODE_A || hba->lanes_per_direction != 2) {
		err = -ERANGE;
		goto out_variant_clear;
	}''')
        s = once(s,'ufs_qcom_setup_clocks(hba, true, POST_CHANGE);',
                 '/* PHY power-on is deferred until checked host reset. */')
        s = once(s,'if (err)\n\t\t\tdev_err(hba->dev, "cfg core clk ctrl failed\\n");',
                 'if (err)\n\t\t\treturn err;')
        s = once(s,'ufs_qcom_bw_table[MODE_MAX][0][0].mem_bw,\n\t\t\t\t  ufs_qcom_bw_table[MODE_MAX][0][0].cfg_bw',
                 '7376, 1000')
        s = once(s,'static int ufs_qcom_probe(struct platform_device *pdev)',
                 '''extern bool y2q_permit(void);
extern void y2q_ufs_note(const char *fmt, ...) __printf(1,2);
static atomic_t probed = ATOMIC_INIT(0);
static int ufs_qcom_probe(struct platform_device *pdev)''')
        s = once(s,'/* Perform generic probe */','''if (!of_machine_is_compatible("samsung,y2q") ||
	    !of_device_is_compatible(dev->of_node, "qcom,sm8250-ufshc") ||
	    of_property_present(dev->of_node, "reset-gpios") ||
	    !y2q_permit() || atomic_xchg(&probed, 1))
		return -ENODEV;
	/* Never autosuspend or retry a rejected preamble. */
	pm_runtime_get_noresume(dev);
	y2q_ufs_note("probe=1\\n");''')
        s = once(s,'err = ufshcd_pltfrm_init(pdev, vops);','''err = ufshcd_pltfrm_init(pdev, vops);
	y2q_ufs_note("bind_rc=%d\\n", err);
	if (err == -EPROBE_DEFER)
		return -ENODEV;''')
        s = once(s,'.pm\t= &ufs_qcom_pm_ops,','''/* No SCSI host, W-LU, suspend or power callbacks. */
		.suppress_bind_attrs = true,
		.probe_type = PROBE_FORCE_SYNCHRONOUS,''')
        s = once(s,'static const struct dev_pm_ops ufs_qcom_pm_ops =',
                 'static const struct dev_pm_ops ufs_qcom_pm_ops __maybe_unused =')
        s = once(s,'module_platform_driver(ufs_qcom_pltform);','''int y2q_register_host(void);
int y2q_register_host(void)
{
	int err = platform_driver_register(&ufs_qcom_pltform);

	return err ?: (atomic_read(&probed) ? 0 : -ENODEV);
}''')
        return s

    def core(s):
        pin(s,'a99c7260652e6e40ced80685af95027ca5f857d2bd68be48a059233b00485fd6')
        # This host never gets registered, and has no MCQ. Remove both
        # normal legacy doorbell sites as a second independent constraint.
        for key,reg in [('tag','TRANSFER'),('task_tag','TASK')]:
            s = once(s,f'ufshcd_writel(hba, 1 << {key}, REG_UTP_{reg}_REQ_DOOR_BELL);',
                     'dev_err(hba->dev, "y2q generic issue refused\\n");')
        s = once(s,'queue_work(hba->eh_wq, &hba->eh_work);',
                 '/* An error ends this trial. Never launch recovery I/O. */')
        s = once(s,'for (retry = 3; retry > 0; retry--) {','for (retry = 1; retry > 0; retry--) {')
        s = once(s,'\t\tufshcd_vops_hce_enable_notify(hba, PRE_CHANGE);\n\n\t\t/* start controller',
                 '''		if (ufshcd_vops_hce_enable_notify(hba, PRE_CHANGE))
			return -EIO;
		if (ufshcd_readl(hba, REG_CONTROLLER_ENABLE) ||
		    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
		    ufshcd_readl(hba, REG_UTP_TASK_REQ_LIST_RUN_STOP) ||
		    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
		    ufshcd_readl(hba, REG_UTP_TASK_REQ_DOOR_BELL))
			return -EBUSY;

		/* start controller''')
        s = once(s,'\n\tufshcd_vops_hce_enable_notify(hba, POST_CHANGE);\n\n\treturn 0;',
                 '\n\treturn ufshcd_vops_hce_enable_notify(hba, POST_CHANGE);')
        s = once(s,'int retries = DME_LINKSTARTUP_RETRIES;', 'int retries = 0;')
        s = once(s,'\t\tufshcd_vops_link_startup_notify(hba, PRE_CHANGE);',
                 '\t\tret = ufshcd_vops_link_startup_notify(hba, PRE_CHANGE);\n\t\tif (ret)\n\t\t\treturn ret;')
        s = once(s,'ret = ufshcd_make_hba_operational(hba);\nout:',
                 '/* Never program generic request/task lists. */\n\tret = 0;\nout:')
        anchor = 'int ufshcd_init(struct ufs_hba *hba, void __iomem *mmio_base, unsigned int irq)'
        s = once(s,'/**\n * ufshcd_init -',r'''extern void y2q_ufs_note(const char *fmt, ...) __printf(1,2);
extern bool y2q_permit(void);
extern bool y2q_stream_report(char *);
extern int y2q_owned(struct device *, void __iomem *);

static int y2q_retire(struct ufs_hba *hba)
{
	char routes[550];
	u32 val;
	bool mapped = y2q_stream_report(routes);

	y2q_ufs_note("%s", routes);
	if (!mapped || !y2q_permit() ||
	    ufshcd_readl(hba, REG_CONTROLLER_CAPABILITIES) != 0x1587031f ||
	    ufshcd_readl(hba, REG_UFS_VERSION) != 0x300 ||
	    ufshcd_readl(hba, REG_INTERRUPT_ENABLE) ||
	    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
	    ufshcd_readl(hba, REG_UTP_TASK_REQ_DOOR_BELL))
		return -EBUSY;
	ufshcd_writel(hba, 0, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	ufshcd_writel(hba, 0, REG_UTP_TASK_REQ_LIST_RUN_STOP);
	if (ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
	    ufshcd_readl(hba, REG_UTP_TASK_REQ_LIST_RUN_STOP) ||
	    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
	    ufshcd_readl(hba, REG_UTP_TASK_REQ_DOOR_BELL))
		return -EBUSY;
	ufshcd_writel(hba, 0, REG_CONTROLLER_ENABLE);
	return readl_poll_timeout(hba->mmio_base + REG_CONTROLLER_ENABLE, val,
				  !val, 10, 100000);
}

static int y2q_start(struct ufs_hba *hba)
{
	struct ufs_clk_info *clk;
	char routes[550];
	int rc;

	if (hba->mcq_sup || hba->mcq_enabled || !hba->lsdb_sup || hba->caps ||
	    hba->ufs_version != 0x300 || !y2q_permit())
		return -EINVAL;
	list_for_each_entry(clk, &hba->clk_list_head, list) {
		unsigned long hz = clk_get_rate(clk->clk);
		y2q_ufs_note("clock %s=%lu\n", clk->name, hz);
		if ((!strcmp(clk->name,"ref_clk") && hz != 19200000) ||
		    ((!strcmp(clk->name,"core_clk") || !strcmp(clk->name,"core_clk_unipro")) &&
		     (hz < 37500000 || hz > 300000000)))
			return -ERANGE;
	}
	hba->ufshcd_state = UFSHCD_STATE_RESET;
	ufshcd_set_ufs_dev_active(hba);
	rc = ufshcd_hba_execute_hce(hba);
	y2q_ufs_note("bcr_phy_hce=%d\n", rc);
	if (!rc && y2q_permit()) {
		rc = ufshcd_link_startup(hba);
		y2q_ufs_note("startup=%d\n", rc);
	} else if (!rc) {
		rc = -ETIME;
	}
	ufshcd_writel(hba, 0, REG_INTERRUPT_ENABLE);
	ufshcd_readl(hba, REG_INTERRUPT_ENABLE);
	ufshcd_disable_irq(hba);
	if (rc)
		return rc;
	if (hba->saved_err || hba->saved_uic_err ||
	    hba->ufshcd_state != UFSHCD_STATE_RESET ||
	    !y2q_stream_report(routes) || !y2q_permit())
		return -EIO;
	y2q_ufs_note("post-reset %s", routes);
	return y2q_owned(hba->dev, hba->mmio_base);
}

/**
 * ufshcd_init -''')
        assert s.count(anchor)==1
        s = once(s,'hba->irq = irq;\n\thba->vps = &ufs_hba_vps;',r'''hba->irq = irq;
	hba->vps = &ufs_hba_vps;
	err = y2q_retire(hba);
	y2q_ufs_note("retire=%d\n", err);
	if (err)
		return err;''')
        s = s[:s.index(anchor)] + once(s[s.index(anchor):],'\t/* Reset the attached device */\n\tufshcd_device_reset(hba);',r'''	/* Retain all resources even after a failed link or pending command.
	 * Never enter scan, query discovery, power transitions or shutdown. */
	err = y2q_start(hba);
	y2q_ufs_note("read_rc=%d\n", err);
	return 0;

	/* Unreachable upstream discovery. */
	ufshcd_device_reset(hba);''')
        return s

    modify(src,'drivers/clk/qcom/reset.c',reset)
    modify(src,'drivers/ufs/host/ufs-qcom.c',qcom)
    modify(src,'drivers/ufs/core/ufshcd.c',core)
    # Keep mappings and clocks through the same verified guardian restart
    # path Debian1 uses for a live PCI DMA owner.
    modify(src,'kernel/reboot.c',lambda s:once(s,
        'smp_load_acquire(&y2q_reason_verified) && y2q_station_spent()',
        'smp_load_acquire(&y2q_reason_verified)'))

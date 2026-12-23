"""U4 only. Compose over the pinned U3 inputs, keeping its wire gate."""
from pathlib import Path
import hashlib
import re

here = Path(__file__).resolve().parent


def queue(src,once):
    init=src/'init'
    helper=(here.parent/'ufs-link/nop-list.h').read_text()
    assert hashlib.sha256(helper.encode()).hexdigest()=='cdf55d86761c98c44cf4a859955c56cffaa0d7c00caec4095e183bcd8ecd658b'
    (init/'nop-list.h').write_text(helper)
    file=init/'y2q-read.c'
    s=once(file.read_text(),'static int issued;', 'static int issued;\nstatic bool read_sent;')
    s=once(s,'    issued++;', '''    if (step==GPT) {
        if (read_sent) return -EPERM;
        read_sent=true;
    }
    issued++;''')
    s=once(s,'    rc=transfer(SET_INIT);','''    if (inject("fallback") && issued==1) return -EPROTO;
    rc=transfer(SET_INIT);''')
    anchor='static atomic_t taken = ATOMIC_INIT(0);'
    s=once(s,anchor,(here/'warm.inc').read_text()+'\n'+anchor)
    s=once(s,'    return y2q_owned(&pdev->dev,b);',r'''    {
        dma_addr_t old;
        int rc;
        void *unused=dma_alloc_coherent(&pdev->dev,PAGE_SIZE,&old,GFP_KERNEL);
        if (!unused || !old) return -ENOMEM;
        memset(unused,0,PAGE_SIZE);
        dma_wmb();
        writel(upper_32_bits(old),b+0x54);
        writel(lower_32_bits(old),b+0x50);
        writel(1,b+0x60);
        rc=y4_warm(&pdev->dev,b);
        y2q_ufs_note("warm_rc=%d\n",rc);
        if (rc!=-ENOLINK) return rc;
        if (readl(b+0x58) || readl(b+0x78) || read_sent) return -EBUSY;
        if (readl(b+0x34)) {
            writel(0,b+0x60);
            writel(0,b+0x50);
            writel(0,b+0x34);
        }
        writel(readl(b+0x20),b+0x20);
        writel(1,b+0x34);
        writel(UIC_CMD_DME_LINK_STARTUP,b+0x90);
        if (readl_poll_timeout(b+0x20,val,val & UIC_COMMAND_COMPL,10,100000))
            return -ETIMEDOUT;
    }
    return y2q_owned(&pdev->dev,b);''')
    file.write_text(s)


def adapt(modify,once):
    def core(s):
        s=once(s,'extern int y2q_owned(','''extern int y4_warm(struct device *, void __iomem *);
extern void y4_trace(void __iomem *, const char *);
extern int y2q_owned(''')
        s=once(s,'hba->vps = &ufs_hba_vps;\n\terr = y2q_retire(hba);',r'''hba->vps = &ufs_hba_vps;
	err = y4_warm(dev, mmio_base);
	y2q_ufs_note("warm_rc=%d\n", err);
	if (err != -ENOLINK) {
		y2q_ufs_note("read_rc=%d\n", err);
		return 0;
	}
	y4_trace(mmio_base, "cold-entry");
	err = y2q_retire(hba);''')
        # One cold path only. No nested link retries or post-UTP replay.
        i=s.index('static bool y3_retry(')
        s=s[:i]+s[s.index('/**\n * ufshcd_send_uic_cmd',i):]
        i=s.index('static int y3_startup(')
        j=s.index('\t\tif (!y3_retry(',i)
        s=s[:j]+'''\t\treturn rc;
	}
}

'''+s[s.index('static int y2q_start(',j):]
        s=once(s,'for (y3_try = 1; y3_try <= 2; y3_try++) {','y3_try = 1;\n\t{')
        s=once(s,'\t\tpowered = !rc;','\t\tpowered = !rc;\n\t\tif (powered)\n\t\t\ty4_trace(hba->mmio_base, "hce");')
        # Keep a single continuous HPM load vote on each supply in the hold driver.
        s=once(s,'ret = regulator_set_load(vreg->reg, ua);','''if (!strcmp(vreg->name, "vcc") || !strcmp(vreg->name, "vccq") ||
	    !strcmp(vreg->name, "vccq2"))
		return 0;
	ret = regulator_set_load(vreg->reg, ua);''')
        s=once(s,'return y2q_owned(hba->dev, hba->mmio_base);',
               'y4_trace(hba->mmio_base, "cold-owned-next");\n\treturn y2q_owned(hba->dev, hba->mmio_base);')
        return s.replace('U3 a=', 'U4 a=')

    def host(s):
        s=once(s,'extern int y3_reset_device(void);','''extern void y4_trace(void __iomem *, const char *);
extern int y3_reset_device(void);
static ktime_t released;''')
        s=once(s,'if (++pass > 2)','if (++pass > 1)')
        s=once(s,'if (pass == 2) {','y4_trace(hba->mmio_base, "after-bcr");\n\t{')
        s=once(s,'ret = y3_reset_device();','ret = y3_reset_device();\n\t\treleased = ktime_get();')
        s=once(s,'ret = phy_set_mode_ext(phy, mode, host->phy_gear);','''/* The initial vendor profile is non-G4 series B. No HS request. */
	if (mode != PHY_MODE_UFS_HS_A || host->phy_gear != UFS_HS_G4)
		return -EINVAL;
	ret = phy_set_mode_ext(phy, PHY_MODE_UFS_HS_B, UFS_HS_G3);''')
        s=once(s,'ret = phy_calibrate(phy);','''y4_trace(hba->mmio_base, "powered");
	ret = phy_calibrate(phy);
	if (!ret)
		y4_trace(hba->mmio_base, "pcs-ready");''')
        s=once(s,'err = ufshcd_disable_host_tx_lcc(hba);',r'''err = ufshcd_disable_host_tx_lcc(hba);
		y4_trace(hba->mmio_base, "pre-link");
		pr_info("U4 release_settled_to_prelink_us=%lld\n", ktime_us_delta(ktime_get(), released));''')
        s=once(s,'ufs_qcom_assert_reset(host->hba);','''ufs_qcom_assert_reset(host->hba);
	if (!(ufshcd_readl(host->hba, REG_UFS_CFG1) & UFS_PHY_SOFT_RESET))
		return -EIO;
	pr_info("U4 phy reset asserted cfg1=%x\\n", ufshcd_readl(host->hba, REG_UFS_CFG1));''')
        s=once(s,'ufs_qcom_deassert_reset(host->hba);','''ufs_qcom_deassert_reset(host->hba);
	if (ufshcd_readl(host->hba, REG_UFS_CFG1) & UFS_PHY_SOFT_RESET)
		return -EIO;
	pr_info("U4 phy reset released cfg1=%x\\n", ufshcd_readl(host->hba, REG_UFS_CFG1));''')
        return s.replace('U3 a=', 'U4 a=')

    def pin(s):
        # Do not deschedule for a tick with RST_n low.
        i=s.index('\traw_spin_unlock_irqrestore(&p->lock, flags);',s.index('t = ktime_get();',s.index('static int y3_pulse(')))
        s=s[:i]+'''\t/* Release unconditionally, including on a bad low readback. */
	udelay(12);
'''+s[s.index('\tmsm_writel_io(io, p, g);',i):]
        s=once(s,'\traw_spin_unlock_irqrestore(&p->lock, flags);\n\telapsed = ktime_us_delta(ktime_get(), t);\n\tusleep_range(10, 15);',
               '\telapsed = ktime_us_delta(ktime_get(), t);\n\traw_spin_unlock_irqrestore(&p->lock, flags);\n\tudelay(12);')
        return s

    def apply(src,name,transform):
        handlers={'drivers/ufs/core/ufshcd.c':core,'drivers/ufs/host/ufs-qcom.c':host,
                  'drivers/pinctrl/qcom/pinctrl-msm.c':pin}
        if name in handlers:
            modify(src,name,lambda s:handlers[name](transform(s)))
        else:
            modify(src,name,transform)
    return apply


def initial_table(vendor):
    # Parse pinned data, never execute a vendor header. See the prior
    # ARM64 audit of all 16 stock table selections and write widths.
    raw=(Path(vendor)/'drivers/phy/qualcomm/phy-qcom-ufs-qmp-v4.h').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='ce74e87d6d86b82205aa1fbb9a3664e631453e778311fb8584d2ac4b80bb6833'
    s=raw.decode()
    offsets={}
    for name,region,lane,reg in re.findall(r'#define\s+(\w+)\s+(\w+)_OFF\((?:([01]),\s*)?(0x\w+)\)',s):
        offset={'COM':0,'TX':0x400,'RX':0x600,'PHY':0xc00}[region]+int(lane or '0')*0x400+int(reg,16)
        offsets[name]=offset
    rows=[]
    for name,n in [('rate_A_no_g4',78),('2nd_lane_no_g4',41),('rate_B',1)]:
        block=s.split('phy_cal_table_'+name+'[] = {')[1].split('};')[0]
        parts=re.findall(r'UFS_QCOM_PHY_CAL_ENTRY\((\w+),\s*(0x\w+)\)',block)
        assert len(parts)==n, (name,len(parts))
        for key,value in parts:
            addr=offsets[key]
            assert 0<=addr<=0xde0 and not addr%4 and 0<=int(value,16)<=255
            rows.append((addr,int(value,16)))
    assert rows[0]==(0xc04,1) and rows[-2]==(0xde0,2)
    return '\n'.join(f'\t\t\t{{ 0x{a:x}, 0x{v:02x} }},' for a,v in rows)


def extra(src,mode,modify,once,argv):
    if mode=='model':
        return
    watch=src/'init/watch.inc'
    body=once(watch.read_text(),'rails[i].load && (TRIAL == 1 || i == 0 || i == 4)','rails[i].load')
    body=once(body,'{ "vcc", 2504000','{ "vcc", 2944000')
    watch.write_text(once(body,'report[3500]','report[3980]'))

    def rsc(s):
        anchor='static irqreturn_t tcs_tx_done(int irq, void *p)'
        s=once(s,anchor,(here/'vcc.inc').read_text()+'\n'+anchor)
        s=once(s,'trace_rpmh_tx_done(drv, i, req);','''if (y4_is_read(req))
			req->cmds[0].data = read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_RESP_DATA], i, 0);
		trace_rpmh_tx_done(drv, i, req);''')
        s=once(s,'u32 cmd_msgid = CMD_MSGID_LEN | CMD_MSGID_WRITE;',
               'u32 cmd_msgid = CMD_MSGID_LEN | (y4_is_read(msg) ? 0 : CMD_MSGID_WRITE);')
        anchor='write_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_DATA], tcs_id, j, cmd->data);'
        return once(s,anchor,'if (!y4_is_read(msg))\n\t\t\t'+anchor)

    def vrm(s):
        anchor='#define RPMH_REGULATOR_REG_VRM_VOLTAGE'
        s=once(s,anchor,'extern void y4_ldoa17(struct device *, u32, bool);\n'+anchor)
        s=once(s,'vreg->rdesc.name = rpmh_data->name;', '''if (!strcmp(rpmh_resource_name, "ldoa17"))
		y4_ldoa17(dev, vreg->addr, false);
	vreg->rdesc.name = rpmh_data->name;''')
        return once(s,'if (!ret)\n\t\tvreg->enabled = enable;', '''if (!ret && enable && vreg->addr == cmd_db_read_addr("ldoa17"))
		y4_ldoa17(vreg->dev, vreg->addr, true);
	if (!ret)
		vreg->enabled = enable;''')

    def qmp(s):
        s=once(s,'if (!cfg->no_pcs_sw_reset)\n\t\treturn 0;',
               'if (!cfg->no_pcs_sw_reset && cfg != &sm8250_ufsphy_cfg)\n\t\treturn 0;')
        anchor='qphy_setbits(pcs, cfg->regs[QPHY_PCS_POWER_DOWN_CONTROL], SW_PWRDN);'
        s=once(s,anchor,'''if (cfg == &sm8250_ufsphy_cfg) {
		qphy_clrbits(qmp->rx, 0x134, BIT(5));
		qphy_clrbits(qmp->rx2, 0x134, BIT(5));
	}
	'''+anchor)
        s=once(s,'\tqmp_ufs_init_registers(qmp, cfg);','''	if (cfg == &sm8250_ufsphy_cfg) {
		static const struct { u16 off; u8 val; } table[] = {
'''+initial_table(argv[6])+r'''
		};
		unsigned int i;

		writel(1, pcs + 8);
		pr_info("U4 phy hold swrst=%x start=%x\n", readl(pcs+8), readl(pcs));
		for (i = 0; i < ARRAY_SIZE(table); i++)
			writel_relaxed(table[i].val, qmp->serdes + table[i].off);
		writel(0, pcs + 8);
		readl(pcs+8);
	} else {
		qmp_ufs_init_registers(qmp, cfg);
	}''')
        return once(s,'/* start SerDes */','''if (cfg == &sm8250_ufsphy_cfg)
		qphy_clrbits(pcs, 0x148, BIT(1));
	/* start SerDes */''')

    modify(src,'drivers/soc/qcom/rpmh-rsc.c',rsc)
    modify(src,'drivers/regulator/qcom-rpmh-regulator.c',vrm)
    modify(src,'drivers/phy/qualcomm/phy-qcom-qmp-ufs.c',qmp)

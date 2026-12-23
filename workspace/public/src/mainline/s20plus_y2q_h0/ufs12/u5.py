"""U5 shared probe and board-only owner hooks. Apply after U4."""
from pathlib import Path

here=Path(__file__).resolve().parent


def apply(src,mode,once):
    def code(name):
        return (here/name).read_text()

    file=src/'init/watch.inc'
    s=file.read_text()
    anchor='static int sample_hci(void)'
    s=once(s,anchor,'''/* Pre-bind only. Map DT resources instead of synthesizing addresses. */
static void __iomem *y5_sample_map(const char *path, const char *compat, size_t need)
{
	struct device_node *node = of_find_node_by_path(path);
	struct resource res;
	void __iomem *base = NULL;

	if (of_device_is_compatible(node, compat) && of_device_is_available(node) &&
	    !of_address_to_resource(node, 0, &res) && resource_size(&res) >= need)
		base = of_iomap(node, 0);
	of_node_put(node);
	return base;
}

'''+anchor)
    s=once(s,'h = ioremap(0x1d84000, 0x3000);',
           'h = y5_sample_map("/soc@0/ufshc@1d84000", "qcom,sm8250-ufshc", 0x3000);')
    s=once(s,'p = ioremap(0x1d87000, 0x1000);',
           'p = y5_sample_map("/soc@0/phy@1d87000", "qcom,sm8250-qmp-ufs-phy", 0x1000);')
    s=once(s,'static int ufs_worker(',code('isolate5.inc')+
           '\nextern int y5_stage(const char *);\nstatic int ufs_worker(')
    s=once(s,'pr_info("Y2Q_UFS U%d worker=%d\\n", TRIAL, rc);',
           'pr_info("Y2Q_UFS U%d worker=%d\\n", TRIAL, rc);\n\tif (rc != -ETIME)\n\t\ty5_stage("done");')
    file.write_text(s)

    file=src/'init/y2q-read.c'
    s=file.read_text()
    i=s.index('static DECLARE_COMPLETION(start);')
    s=s[:i]+code('progress5.inc')+'\n'+s[s.index('int y2q_cold(void);',i):]
    anchor='static int sequence(void)'
    s=once(s,anchor,'int y5_stage(const char *);\n'+anchor)
    s=once(s,'int rc=transfer(NOP);','int rc;\n    if (y5_stage("nop")) return -EPERM;\n    rc=transfer(NOP);')
    for step,name in [('SET_INIT','init-set'),('TUR','tur'),('CAP','capacity'),('GPT','read10')]:
        anchor='    rc=transfer('+step+');'
        s=once(s,anchor,'    if (y5_stage("'+name+'")) return -EPERM;\n'+anchor)
    s=once(s,'    for (int i=0; i<100; i++) {',
           '    if (y5_stage("init-poll")) return -EPERM;\n    for (int i=0; i<100; i++) {')
    s=once(s,'if (rc==-EAGAIN) rc=transfer(TUR);','''if (rc==-EAGAIN) {
        if (y5_stage("tur-ua")) return -EPERM;
        rc=transfer(TUR);
    }''')
    s=once(s,'    if (atomic_xchg(&once,1)', '    if (y5_stage("streams")) return -EPERM;\n    if (atomic_xchg(&once,1)')
    s=once(s,'    y4_trace(b,"inherited");','''    if (y5_stage("inherited-hci")) return -EPERM;
    y4_trace(b,"inherited");''')
    i=s.index('    if (dma_set_mask_and_coherent')
    s=s[:i]+'    if (y5_stage("warm-dma")) return -EPERM;\n'+s[i:]
    s=once(s,'    if (!y4_streams() || !y2q_permit() || !swap_list(','''    if (y5_stage("swap")) return -EPERM;
    if (!y4_streams() || !y2q_permit() || !swap_list(''')
    anchor='    y2q_ufs_note("sequence=%d issued=%d sha256_match=%d\\n",rc,issued,!rc);'
    assert s.count(anchor)==2
    # Progress marker only. A missing receipt must never skip the HCI stop.
    s=s.replace(anchor,anchor+'\n    (void)y5_stage("stop");')
    s=once(s,'    if (atomic_xchg(&taken,1)', '    if (y5_stage("cold-dma")) return -EPERM;\n    if (atomic_xchg(&taken,1)')
    s=once(s,'        if (rc!=-ENOLINK) return rc;',
           '        if (rc!=-ENOLINK) return rc;\n        if (y5_stage("cold-retire")) return -EPERM;')
    s=once(s,'    if (!inject("manual"))\n        complete(&start);','''    if (!inject("manual") && !inject("no-acm")) {
        int rc=y5_stage("armed");
        if (rc) return rc;
        complete(&start);
    }''')
    s=once(s,'    return launch();','''    if (y5_stage("platform")) return -EPERM;
    return launch();''')
    file.write_text(s.replace('U4 ', 'U5 '))
    if mode=='model':
        return

    file=src/'drivers/phy/qualcomm/phy-qcom-qmp-ufs.c'
    s=file.read_text()
    anchor='static int qmp_ufs_probe(struct platform_device *pdev)'
    s=once(s,anchor,'''/* Built-in, fixed SM8250 board. Publish only after successful probe. */
static void __iomem *y5_ready_pcs;
void __iomem *y5_pcs(void);
void __iomem *y5_pcs(void)
{
	return smp_load_acquire(&y5_ready_pcs);
}

'''+anchor)
    s=once(s,'return PTR_ERR_OR_ZERO(phy_provider);','''if (!IS_ERR_OR_NULL(phy_provider) && qmp->cfg == &sm8250_ufsphy_cfg)
		smp_store_release(&y5_ready_pcs, qmp->pcs);
	return PTR_ERR_OR_ZERO(phy_provider);''')
    file.write_text(s.replace('U4 ', 'U5 '))
    file=src/'drivers/ufs/core/ufshcd.c'
    s=file.read_text()
    i=s.index('p = powered ? ioremap(')
    j=s.index('y2q_ufs_note("a=%d %s pcs=',i)
    s=s[:i]+'''p = powered ? y5_pcs() : NULL;
	if (p)
		ready = readl(p+0x180);
	'''+s[j:]
    s=once(s,'static void y3_snapshot(','''extern void __iomem *y5_pcs(void);
extern int y5_stage(const char *);
static void y3_snapshot(''')
    for anchor,label in [('y4_trace(mmio_base, "cold-entry");','cold-retire'),
                         ('err = ufshcd_hba_init(hba);','cold-host'),
                         ('rc = ufshcd_hba_execute_hce(hba);','bcr'),
                         ('rc = !y3_timeout && y2q_permit() ? ufshcd_link_startup(hba) : -ETIME;','link')]:
        if label=='link':
            s=once(s,'if (!rc)\n\t\t\t'+anchor,
                'if (!rc && y5_stage("link"))\n\t\t\trc = -ECANCELED;\n\t\tif (!rc)\n\t\t\t'+anchor)
        else:
            pad='\t\t' if label=='bcr' else '\t'
            s=once(s,pad+anchor,pad+'if (y5_stage("'+label+'"))\n'+pad+'\treturn -ECANCELED;\n'+pad+anchor)
    file.write_text(s.replace('U4 ', 'U5 '))
    file=src/'drivers/ufs/host/ufs-qcom.c'
    s=once(file.read_text(),'extern int y3_reset_device(void);','extern int y3_reset_device(void);\nextern int y5_stage(const char *);')
    for anchor,label in [('ret = y3_reset_device();','rst-n'),('ret = phy_init(phy);','phy-power'),
                         ('ret = phy_calibrate(phy);','calibrate'),('ufs_qcom_select_unipro_mode(host);\n\n\treturn 0;', 'hce')]:
        pad='\t\t' if label=='rst-n' else '\t'
        s=once(s,pad+anchor,pad+'if (y5_stage("'+label+'"))\n'+pad+'\treturn -ECANCELED;\n'+pad+anchor)
    file.write_text(s.replace('U4 ', 'U5 '))
    for name in ('drivers/regulator/qcom-rpmh-regulator.c','drivers/soc/qcom/rpmh-rsc.c'):
        file=src/name
        file.write_text(file.read_text().replace('U4 ', 'U5 '))

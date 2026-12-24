// SPDX-License-Identifier: GPL-2.0-only
static int link_rc = -ENODEV;
int y7_select(struct ufs_hba *hba);
int y7_select(struct ufs_hba *hba)
{
    if (adapter || !y2q_permit()) return -EPERM;
    adapter = hba;
    y2q_ufs_note("variant=%c\n",Y7_COLD ? 'C' : 'W');
    return 0;
}

int y2q_owned(struct device *dev, void __iomem *b);
int y2q_owned(struct device *dev, void __iomem *b)
{
    int rc;
#ifdef Y8_PROBE
    rc = y8_stage("cold-dma");
    if (rc) return rc;
    if (!y4_streams()) return y8_fail("translated_streams",0,1,1,-EPERM);
#else
    if (!Y7_COLD || y5_stage("cold-dma") || !y4_streams()) return -EPERM;
#endif
    x.base = b;
    x.hcs = readl(b+REG_CONTROLLER_STATUS);
    x.is = readl(b+REG_INTERRUPT_STATUS);
    if ((x.hcs & 0xff) != 15 || (x.is & ~(UIC_COMMAND_COMPL | UIC_LINK_STARTUP)) ||
        !swap_ready(&x,0,0,false)) {
#ifdef Y8_PROBE
        y4_trace(b,"cold-refused");
        pr_info("U8 refuse check=cold_entry measured=%x/%x/%d limit=hcs_low_0xf/is_mask_0x%x/zero_base_idle_1\n",
                x.hcs,x.is,swap_ready(&x,0,0,false),UIC_COMMAND_COMPL | UIC_LINK_STARTUP);
#endif
        return -EBUSY;
    }
#ifdef Y9
    if ((readl(b) & 31) != 31)
        return y8_fail("nutrs",(readl(b)&31)+1,32,32,-ERANGE);
#endif
    rc = y7_alloc(dev);
#ifdef Y8_PROBE
    if (rc) return y8_fail("dma_alloc_map",rc,0,0,rc);
#endif
    if (rc) return rc;
    if (!swap_ready(&x,0,0,false) || !y2q_permit()) return -EPERM;
    writel(0,b+REG_UTP_TRANSFER_REQ_LIST_BASE_H);
    if (!swap_ready(&x,0,0,false)) return -EIO;
    writel(lower_32_bits(x.slot.list_dma),b+REG_UTP_TRANSFER_REQ_LIST_BASE_L);
    if (!swap_ready(&x,x.slot.list_dma,0,false)) return -EIO;
    writel(1,b+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
    return link_rc = y7_init_link();
}

#if FIXTURE
/* PCI provides the real UFS LUs. Model the inherited state before either
 * route. No connector, Qualcomm register or live device is accessed. */
static int launch(void)
{
    struct pci_dev *pdev = pci_get_device(0x1b36,0x0013,NULL);
    void __iomem *b;
    struct ufs_hba *hba;
    dma_addr_t old;
    void *unused;
    u32 v;

    if (!pdev || pdev->class != 0x010901 || pdev->driver ||
        pci_enable_device_mem(pdev) || pci_request_region(pdev,0,"u7-vm"))
        return -ENODEV;
    b = pci_iomap(pdev,0,4096);
    if (!b || readl(b+REG_UFS_VERSION)!=0x400 ||
        ufshcd_alloc_host(&pdev->dev,&hba) || y7_select(hba)) return -EINVAL;
    pci_set_master(pdev);
    writel(1,b+REG_CONTROLLER_ENABLE);
    writel(UIC_CMD_DME_LINK_STARTUP,b+REG_UIC_COMMAND);
    if (readl_poll_timeout(b+0x20,v,v & UIC_COMMAND_COMPL,10,100000)) return -ETIME;
    unused = dma_alloc_coherent(&pdev->dev,PAGE_SIZE,&old,GFP_KERNEL);
    if (!unused || !old) return -ENOMEM;
    memset(unused,0,PAGE_SIZE);
    dma_wmb();
    writel(upper_32_bits(old),b+0x54);
    writel(lower_32_bits(old),b+0x50);
    writel(1,b+0x60);
    if (!Y7_COLD) return y4_warm(&pdev->dev,b);
    if (y5_stage("cold-retire") || readl(b+0x58) || readl(b+0x78) ||
        !y4_streams() || inject("busy")) return -EBUSY;
    writel(0,b+0x60);
    writel(0,b+0x34);
    if (readl(b+0x34) || readl(b+0x60) || inject("stuck-reset")) return -EIO;
    writel(0,b+0x50);
    writel(readl(b+0x20),b+0x20);
    if (y5_stage("link")) return -ECANCELED;
    writel(1,b+0x34);
    writel(UIC_CMD_DME_LINK_STARTUP,b+0x90);
    if (readl_poll_timeout(b+0x20,v,v & UIC_COMMAND_COMPL,10,100000) ||
        inject("startup-fail")) return -ENOLINK;
#ifdef Y9
    y9_cold_regs();
#endif
    return y2q_owned(&pdev->dev,b);
}

static int y7_bad_bios(void)
{
    struct scsi_device *sd = scsi_device_lookup(adapter->host,0,0,0);
    static const blk_opf_t ops[] = {
        REQ_OP_WRITE, REQ_OP_WRITE_ZEROES, REQ_OP_DISCARD, REQ_OP_SECURE_ERASE,
        REQ_OP_FLUSH, REQ_OP_WRITE | REQ_PREFLUSH, REQ_OP_WRITE | REQ_FUA,
        REQ_OP_ZONE_APPEND, REQ_OP_ZONE_RESET, REQ_OP_ZONE_RESET_ALL,
        REQ_OP_ZONE_OPEN, REQ_OP_ZONE_CLOSE, REQ_OP_ZONE_FINISH,
        REQ_OP_DRV_IN, REQ_OP_DRV_OUT,
    };
    int rc = -EINVAL;
    if (!sd) return -ENODEV;
    if (scsi_rescan_device(sd) || !get_disk_ro(sd->request_queue->disk))
        goto out;
    for (int i = 0; i < ARRAY_SIZE(ops); i++) {
        struct bio *bio = bio_alloc(sd->request_queue->disk->part0,0,ops[i],GFP_KERNEL);
        int result = submit_bio_wait(bio);
        bio_put(bio);
        if (result != -EIO) goto out;
    }
    pr_info("U7 bad-bios=%zu revalidation=ro\n",ARRAY_SIZE(ops));
    rc = 0;
out:
    scsi_device_put(sd);
    return rc;
}
#else
extern int y2q_register_host(void);
#define launch y2q_register_host
#endif

/* Only these immutable, parameter-free jobs can run. They read through real
 * Debian SCSI disk nodes. No caller-controlled command, filename or size. */
static int y7_observe(void)
{
    static char *const jobs[] = {"partitions","identify","qd1","qd4"};
    int rc = launch();

    y2q_ufs_note("launch=%d link=%d\n",rc,link_rc);
    if (rc || link_rc) return rc ?: link_rc;
    rc = y7_publish();
    for (int i = 0; !rc && i < ARRAY_SIZE(jobs); i++) {
        char *argv[] = {"/usr/bin/u7-observe",jobs[i],NULL};
        char *envp[] = {"PATH=/usr/bin:/bin",NULL};
        if (READ_ONCE(fault_rc) || y5_stage(jobs[i])) {
            rc = -ECANCELED;
            break;
        }
#ifdef Y8_PROBE
        u32 old_irq = READ_ONCE(irq_done), old_fallback = READ_ONCE(fallback_done);
#endif
        WRITE_ONCE(peak,0);
        rc = call_usermodehelper(argv[0],argv,envp,UMH_WAIT_PROC);
        y2q_ufs_note("job=%s rc=%d peak_slots=%u\n",jobs[i],rc,READ_ONCE(peak));
        pr_info("U7 job=%s rc=%d peak_slots=%u\n",jobs[i],rc,READ_ONCE(peak));
#ifdef Y8_PROBE
        y2q_ufs_note("completions=%s interrupt=%u fallback=%u interrupts_seen=%u\n",jobs[i],
            READ_ONCE(irq_done)-old_irq,READ_ONCE(fallback_done)-old_fallback,READ_ONCE(irq_seen));
        pr_info("U8 completions=%s interrupt=%u fallback=%u interrupts_seen=%u\n",jobs[i],
            READ_ONCE(irq_done)-old_irq,READ_ONCE(fallback_done)-old_fallback,READ_ONCE(irq_seen));
#else
        if (!rc && i == 3 && READ_ONCE(peak) < 2) rc = -ENODATA;
#endif
#if FIXTURE
        if (!i && !rc) {
            rc = y7_bad_bios();
            WRITE_ONCE(test_fault,true);
        }
#endif
    }
    if (rc && published) {
        atomic_set(&expired,1);
        wake_up(&queued);
    }
    return rc ?: READ_ONCE(fault_rc);
}

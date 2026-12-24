// SPDX-License-Identifier: GPL-2.0-only
#include <linux/interrupt.h>
#include <linux/irq.h>

/* Only this lock spans the publish-to-doorbell interval and the IRQ's
 * active / DB snapshot. The IRQ never touches a request or a DMA buffer.
 * The pinned pump is the sole owner of result, deadline, copy and release. */
static DEFINE_SPINLOCK(y8_irq_lock);
static u32 y8_ready, irq_done, fallback_done, irq_seen;
bool y8_irq_owner;
irqreturn_t y8_irq(int irq, void *arg);
irqreturn_t y8_irq(int irq, void *arg)
{
    unsigned long flags;
    u32 db;
    if (arg != adapter || !smp_load_acquire(&y8_irq_owner)) return IRQ_NONE;
    spin_lock_irqsave(&y8_irq_lock,flags);
    if (!x.ie || !(readl(x.base+REG_INTERRUPT_STATUS) & UTP_TRANSFER_REQ_COMPL)) {
        spin_unlock_irqrestore(&y8_irq_lock,flags);
        return IRQ_NONE;
    }
    /* W1C before DB, as in ufshcd. Never clear an error or UIC status. */
    writel(UTP_TRANSFER_REQ_COMPL,x.base+REG_INTERRUPT_STATUS);
    db = readl(x.base+REG_UTP_TRANSFER_REQ_DOOR_BELL);
    WRITE_ONCE(irq_seen,irq_seen+1);
    if (!inject("lost-irq")) WRITE_ONCE(y8_ready,y8_ready | (active & ~db));
    spin_unlock_irqrestore(&y8_irq_lock,flags);
    wake_up(&queued);
    return IRQ_HANDLED;
}

static void y8_mask(void)
{
    unsigned long flags;
    if (!x.ie) return;
    spin_lock_irqsave(&y8_irq_lock,flags);
    if (readl(x.base+REG_CONTROLLER_ENABLE) == 1 &&
        swap_base(&x,x.slot.list_dma) &&
        readl(x.base+REG_INTERRUPT_ENABLE) == UTP_TRANSFER_REQ_COMPL) {
        writel(0,x.base+REG_INTERRUPT_ENABLE);
        if (readl(x.base+REG_INTERRUPT_ENABLE))
            pr_info("U8 refuse check=irq_disable measured=%x limit=0\n",
                    readl(x.base+REG_INTERRUPT_ENABLE));
    }
    x.ie = 0;
    spin_unlock_irqrestore(&y8_irq_lock,flags);
    /* Do not give this list to the upstream handler, even on failure. */
    synchronize_irq(adapter->irq);
}

static int y8_enable(void)
{
    int rc;
    if (!y7_live() || active) return y8_fail("irq_idle",active | !y7_live(),0,0,-EBUSY);
#if FIXTURE
    struct pci_dev *pdev = to_pci_dev(adapter->dev);
    /* The fixture claims an unbound device outside pci_device_probe(). */
#ifdef Y9
    if (y8_irq_owner) goto registered;
#endif
    pci_assign_irq(pdev);
    rc = pci_alloc_irq_vectors(pdev,1,1,PCI_IRQ_ALL_TYPES);
    if (rc < 0) return y8_fail("vectors",rc,1,1,rc);
    adapter->irq = pci_irq_vector(pdev,0);
    rc = devm_request_irq(adapter->dev,adapter->irq,y8_irq,IRQF_SHARED,"u8-pci",adapter);
    if (rc) return y8_fail("request_irq",rc,0,0,rc);
#ifdef Y9
registered:
    ;
#endif
#else
    int cpu = raw_smp_processor_id();
    if (adapter->is_irq_enabled) return y8_fail("uic_irq_live",1,0,0,-EBUSY);
    rc = irq_set_affinity(adapter->irq,cpumask_of(cpu));
    if (rc) return y8_fail("ufs_affinity",rc,0,0,rc);
#endif
    if (readl(x.base+REG_INTERRUPT_STATUS) & UTP_TRANSFER_REQ_COMPL)
        writel(UTP_TRANSFER_REQ_COMPL,x.base+REG_INTERRUPT_STATUS);
    if (readl(x.base+REG_INTERRUPT_STATUS))
        return y8_fail("irq_stale",readl(x.base+REG_INTERRUPT_STATUS),0,0,-EBUSY);
    smp_store_release(&y8_irq_owner,true);
#if !FIXTURE
    ufshcd_enable_irq(adapter);
    if (!cpumask_equal(irq_get_effective_affinity_mask(adapter->irq),cpumask_of(cpu)))
        return y8_fail("effective_ufs_cpu",
            cpumask_first(irq_get_effective_affinity_mask(adapter->irq)),cpu,cpu,-EBUSY);
#endif
    x.ie = UTP_TRANSFER_REQ_COMPL;
    writel(x.ie,x.base+REG_INTERRUPT_ENABLE);
    rc = readl(x.base+REG_INTERRUPT_ENABLE);
    if (rc != UTP_TRANSFER_REQ_COMPL)
        return y8_fail("ie",rc,1,1,-EIO);
    y2q_ufs_note("completion=UTRCS irq=%u cpu=%u fallback_ticks=1\n",
                 adapter->irq,raw_smp_processor_id());
    return 0;
}

static void y8_reap(unsigned int t)
{
    unsigned long flags;
    spin_lock_irqsave(&y8_irq_lock,flags);
    if (published) {
        if (y8_ready & BIT(t)) WRITE_ONCE(irq_done,irq_done+1);
        else WRITE_ONCE(fallback_done,fallback_done+1);
    }
    y8_ready &= ~BIT(t);
    active &= ~BIT(t);
    spin_unlock_irqrestore(&y8_irq_lock,flags);
}

// SPDX-License-Identifier: GPL-2.0-only
/* Only the pinned completion owner may change list generation. An actual
 * timeout, stuck doorbell or unexpected UE remains terminal. Never guess
 * that pages held by a failed transfer are safe to return to sd. */
enum y9_action { Y9_NONE, Y9_RESTART, Y9_STOP };
static enum y9_action action;
static DECLARE_COMPLETION(action_done);
static atomic_t reset_spent = ATOMIC_INIT(0);
static int action_rc;
static bool paused;
static unsigned int recoveries;
static unsigned int offline_count;
int y2q_owned(struct device *dev, void __iomem *b);
#if !FIXTURE
extern int y9_restart_hba(struct ufs_hba *);
#endif

static int y9_idle_stop(void)
{
    unsigned long flags;
    unsigned int q;
    int rc;

    spin_lock_irqsave(&queue_lock,flags);
    paused = true;
    q = waiting;
    spin_unlock_irqrestore(&queue_lock,flags);
    if (active || q || inject("recover-busy"))
        return y8_fail("idle_slots",active | q | inject("recover-busy"),0,0,-EBUSY);
    if (!y7_live() || !swap_ready(&x,x.slot.list_dma,1,true))
        return y8_fail("idle_owner",0,1,1,-ENOLINK);
    rc = y8_counts(action == Y9_STOP ? "after" : "pre-reset");
    if (rc) return rc;
    y8_mask();
    if (!y7_live() || !swap_ready(&x,x.slot.list_dma,1,true) || y8_ready)
        return y8_fail("masked_idle",0,1,1,-EBUSY);
    writel(0,x.base+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
    if (!swap_ready(&x,x.slot.list_dma,0,true) || inject("stop-readback"))
        return y8_fail("idle_stop",0,1,1,-EIO);
    y2q_ufs_note("idle_stop=1 recoveries=%u interrupts=%u irq_done=%u fallback=%u\n",
                 recoveries,irq_seen,irq_done,fallback_done);
    pr_info("U9 idle_stop=1 recoveries=%u\n",recoveries);
    return 0;
}

#if FIXTURE
/* QEMU supplies actual HCE, link, list, DMA and INTA. PHY and PA are
 * synthetic. Model the new link's cold PA defaults independently. */
static int y9_model_reset(void)
{
    void __iomem *b = x.base;
    u32 v;
    if (y8_stage("bcr")) return -ECANCELED;
    writel(0,b+0x34);
    if (readl(b+0x34) || readl(b+0x60) || inject("recover-hce"))
        return y8_fail("hce_off",1,0,0,-EIO);
    writel(0,b+0x50);
    writel(readl(b+0x20),b+0x20);
    if (y8_stage("link")) return -ECANCELED;
    writel(1,b+0x34);
    writel(UIC_CMD_DME_LINK_STARTUP,b+0x90);
    if (readl_poll_timeout(b+0x20,v,v & UIC_COMMAND_COMPL,10,100000) ||
        inject("recover-link"))
        return y8_fail("new_link",0,1,1,-ENOLINK);
    y9_cold_regs();
    return y2q_owned(adapter->dev,b);
}
#endif

static int y9_restart(void)
{
    unsigned long flags;
    int rc;
    u8 old_depth[4];
    dma_addr_t previous = x.slot.list_dma;

    if (atomic_cmpxchg(&reset_spent,0,1))
        return y8_fail("reset_spent",1,0,0,-EALREADY);
    pr_info("U9 software_fault=1 recovery_attempt=1\n");
    y2q_ufs_note("software_fault=1 recovery_attempt=1\n");
    rc = y9_idle_stop();
    if (rc) return rc;
    if (!y4_streams() || !y2q_permit() || !swap_ready(&x,previous,0,true))
        return y8_fail("reset_owner",0,1,1,-EBUSY);
    memcpy(old_depth,lu_depth,sizeof(old_depth));
    published = false;
    started = pm_sent = false;
    y8_pass = 0;
    y9_second = true;
    ua_total = 0;
    /* No address is freed. y2q_owned allocates a distinct zeroed list
     * and checks every page again, including both translation endpoints. */
#if FIXTURE
    rc = y9_model_reset();
#else
    rc = y9_restart_hba(adapter);
#endif
    if (rc) return y8_fail("requalify",rc,0,0,rc);
    if (previous == x.slot.list_dma)
        return y8_fail("fresh_list",0,1,1,-ESTALE);
    if (shared_depth && shared_depth < adapter->host->can_queue)
        return y8_fail("shared_depth",shared_depth,adapter->host->can_queue,255,-ERANGE);
    for (int i=0; i<4; i++) {
        u32 needed = min_t(u32,old_depth[i],adapter->host->can_queue);
        if (lu_depth[i] < needed)
            return y8_fail("resume_depth",lu_depth[i],needed,255,-ERANGE);
    }
    if (atomic_read(&expired) || !y7_live())
        return y8_fail("resume_live",0,1,1,-ENOLINK);
    rc = y8_enable();
    if (rc) return rc;
    published = true;
    recoveries++;
    spin_lock_irqsave(&queue_lock,flags);
    paused = false;
    spin_unlock_irqrestore(&queue_lock,flags);
    pr_info("U9 recovery=1 fresh_list=1 service=1\n");
    y2q_ufs_note("recovery=1 fresh_list=1 service=1\n");
    return 0;
}

/* One requester with no writable trigger file. Timeout closes admission.
 * On a failed request never post another action. */
static int y9_control(enum y9_action op)
{
    int rc = y8_stage(op == Y9_STOP ? "clean-stop" : "software-fault");
    if (rc) return rc;
    if (READ_ONCE(fault_rc)) return y8_fail("pump_alive",READ_ONCE(fault_rc),0,0,-EIO);
    reinit_completion(&action_done);
    smp_store_release(&action,op);
    wake_up(&queued);
    if (!wait_for_completion_timeout(&action_done,msecs_to_jiffies(45000))) {
        atomic_set(&expired,1);
        return y8_fail("control_ms",45000,0,44999,-ETIMEDOUT);
    }
    return action_rc;
}

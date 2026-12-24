// SPDX-License-Identifier: GPL-2.0-only
/* ufshcd_alloc_host() installs this template on both platforms. No UFS
 * device-WLUN supplier, PM callbacks, reserved command, TM or reset hook. */
static int y7_sdev_init(struct scsi_device *sdev)
{
    if (sdev->lun >= 4 || sdev->id || sdev->channel || READ_ONCE(fault_rc))
        return -ENXIO;
    sdev->inquiry_len = 36;
    sdev->skip_vpd_pages = sdev->no_report_opcodes = 1;
    sdev->no_start_on_add = sdev->no_write_same = 1;
    return 0;
}

static int y7_sdev_configure(struct scsi_device *sdev, struct queue_limits *lim)
{
    if (sdev->type != TYPE_DISK || sdev->lun >= 4 || sdev->removable)
        return -ENXIO;
    sdev->try_vpd_pages = sdev->try_rc_10_first = 0;
    sdev->use_10_for_rw = 1;
    sdev->skip_ms_page_3f = sdev->skip_ms_page_8 = 1;
    sdev->rpm_autosuspend = 0;
    scsi_change_queue_depth(sdev,min_t(int,sdev->host->can_queue,lu_depth[sdev->lun]));
    return 0;
}

static void y7_complete(struct scsi_cmnd *cmd, bool failed)
{
    cmd->result = failed ? DID_NO_CONNECT << 16 : 0;
    scsi_set_resid(cmd,failed ? scsi_bufflen(cmd) : 0);
    scsi_done(cmd);
}

static enum scsi_qc_status y7_queue(struct Scsi_Host *host, struct scsi_cmnd *cmd)
{
    unsigned long flags;
    spin_lock_irqsave(&queue_lock,flags);
#ifdef Y9
    if (paused) {
        spin_unlock_irqrestore(&queue_lock,flags);
        y7_complete(cmd,true);
        return 0;
    }
#endif
    if (fault_rc || atomic_read(&expired) || cmd->device->lun >= 4 ||
        cmd->device->channel || cmd->device->id ||
        (cmd->sc_data_direction != DMA_FROM_DEVICE && cmd->sc_data_direction != DMA_NONE)) {
        spin_unlock_irqrestore(&queue_lock,flags);
        y7_complete(cmd,true);
        return 0;
    }
    if (waiting == Y7_DEPTH) {
        spin_unlock_irqrestore(&queue_lock,flags);
        return SCSI_MLQUEUE_HOST_BUSY;
    }
    pending[waiting++] = cmd;
    spin_unlock_irqrestore(&queue_lock,flags);
    wake_up(&queued);
    return 0;
}

static enum scsi_timeout_action y7_timeout(struct scsi_cmnd *cmd)
{
    /* Do not let EH detach a command from the sole completion owner. */
    atomic_set(&expired,1);
    wake_up(&queued);
    return SCSI_EH_RESET_TIMER;
}

const struct scsi_host_template y7_template = {
    .name = "ufshcd-y2q-ro",
    .proc_name = "ufshcd-y2q-ro",
    .this_id = -1,
    .sdev_init = y7_sdev_init,
    .sdev_configure = y7_sdev_configure,
    .can_queue = Y7_DEPTH,
    .cmd_per_lun = Y7_DEPTH,
    .max_sectors = Y7_CHUNK >> 9,
    .sg_tablesize = 128,
    .queuecommand = y7_queue,
    .eh_timed_out = y7_timeout,
    .skip_settle_delay = 1,
};

static struct scsi_cmnd *y7_pop(void)
{
    struct scsi_cmnd *cmd = NULL;
    unsigned long flags;
    spin_lock_irqsave(&queue_lock,flags);
    if (waiting) {
        cmd = pending[0];
        waiting--;
        memmove(pending,pending+1,waiting*sizeof(*pending));
    }
    spin_unlock_irqrestore(&queue_lock,flags);
    return cmd;
}

static int y7_dispatch(unsigned int t, struct scsi_cmnd *cmd)
{
    const u8 *c = cmd->cmnd;
    struct request *rq = scsi_cmd_to_rq(cmd);
    struct y7_io io = { .lu = cmd->device->lun, .bytes = scsi_bufflen(cmd) };
    if (req_op(rq) == REQ_OP_READ) {
        if (cmd->cmd_len != 10 || cmd->sc_data_direction != DMA_FROM_DEVICE ||
            blk_rq_bytes(rq) != io.bytes || (blk_rq_pos(rq) & 7) ||
            blk_rq_pos(rq) >> 3 != get_unaligned_be32(c+2))
            return -EPERM;
        io.op = Y_READ;
        io.lba = get_unaligned_be32(c+2);
    } else if (req_op(rq) == REQ_OP_DRV_IN) {
        /* Only kernel discovery. The block ioctl entry rejects passthrough. */
        if (c[0] == INQUIRY && cmd->cmd_len == 6) io.op = Y_INQ;
        else if (c[0] == TEST_UNIT_READY && cmd->cmd_len == 6) io.op = Y_TUR;
        else if (c[0] == SERVICE_ACTION_IN_16 && cmd->cmd_len == 16) io.op = Y_CAP;
        else return -EPERM;
        if (io.bytes && cmd->sc_data_direction != DMA_FROM_DEVICE) return -EPERM;
    } else return -EPERM;
    return y7_ring(t,io,c,cmd->cmd_len);
}

static void y7_offline(int rc)
{
    int offline = 0;
    struct scsi_device *sdev;
    struct scsi_cmnd *cmd;
    unsigned long flags;

    spin_lock_irqsave(&queue_lock,flags);
    WRITE_ONCE(fault_rc,rc);
    spin_unlock_irqrestore(&queue_lock,flags);
    for (int i = 0; i < Y7_DEPTH; i++) {
        cmd = slots[i].cmd;
        slots[i].cmd = NULL;
        if (cmd) y7_complete(cmd,true);
    }
    while ((cmd = y7_pop())) y7_complete(cmd,true);
    if (adapter->scsi_host_added) {
        shost_for_each_device(sdev,adapter->host) {
            mutex_lock(&sdev->state_mutex);
            if (!scsi_device_set_state(sdev,SDEV_OFFLINE))
                offline++;
            mutex_unlock(&sdev->state_mutex);
        }
    }
#ifdef Y9
    offline_count = offline;
    y2q_ufs_note("offline_lus=%d\n",offline);
#endif
    pr_info("U7 offline_lus=%d\n",offline);
    /* No HCE clear, CLR, retries or freeing coherent pages on fault. */
    pr_info("U7 offline=%d submitted=%u active=%x\n",rc,submitted,active);
    y2q_ufs_note("offline=%d submitted=%u active=%x\n",rc,submitted,active);
}

#if FIXTURE
static bool test_fault;
#endif
static int y7_pump(void *unused)
{
    int rc;
    for (;;) {
        if (!y7_live()) {
            rc = atomic_read(&expired) ? -ETIMEDOUT : !y2q_permit() ? -ETIME : -ENOLINK;
            if (rc == -ETIME && !active && swap_ready(&x,x.slot.list_dma,1,true)) {
#ifdef Y8_PROBE
                y8_mask();
#endif
                writel(0,x.base+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
                pr_info("U7 idle_stop=%d\n",swap_ready(&x,x.slot.list_dma,0,true));
            }
            break;
        }
        for (unsigned int t = 0; t < Y7_DEPTH; t++) {
            struct y7_slot *s = slots+t;
            if (s->cmd) continue;
            s->cmd = y7_pop();
            if (!s->cmd) break;
            rc = y7_dispatch(t,s->cmd);
            if (rc) {
                pr_info("U7 reject op=%x len=%u dir=%d bytes=%u rc=%d\n",
                        s->cmd->cmnd[0],s->cmd->cmd_len,s->cmd->sc_data_direction,
                        scsi_bufflen(s->cmd),rc);
                goto failed;
            }
#if FIXTURE
            if (READ_ONCE(test_fault)) {
                if (inject("timeout")) s->deadline = ktime_get();
                if (inject("link-error")) x.hcs ^= 1;
                if (inject("reset")) writel(0,x.base+REG_CONTROLLER_ENABLE);
            }
#endif
        }
#ifdef Y8_PROBE
        bool timed = false;
        if (active) {
            timed = !wait_event_timeout(queued,READ_ONCE(y8_ready) || atomic_read(&expired) ||
                    (READ_ONCE(waiting) && active != GENMASK(Y7_DEPTH-1,0)),1);
            if (READ_ONCE(waiting) && active != GENMASK(Y7_DEPTH-1,0) && !READ_ONCE(y8_ready))
                continue;
        }
#endif
        for (unsigned int t = 0; t < Y7_DEPTH; t++) {
            struct y7_slot *s = slots+t;
            struct scsi_cmnd *cmd = s->cmd;
            if (!cmd) continue;
#ifdef Y8_PROBE
            /* Only a real timeout can reap an unnotified completion. */
            if (!timed && !(READ_ONCE(y8_ready) & BIT(t)) &&
                ktime_before(ktime_get(),s->deadline)) continue;
#endif
            rc = y7_finish(t);
            if (rc == -EINPROGRESS) continue;
            if (rc) goto failed;
            s->cmd = NULL;
            y7_complete(cmd,false);
        }
        if (!active)
            wait_event_timeout(queued,READ_ONCE(waiting) || atomic_read(&expired),
                               msecs_to_jiffies(100));
#ifndef Y8_PROBE
        else
            usleep_range(20,40);
#endif
    }
failed:
#ifdef Y8_PROBE
    if (rc != -ETIME)
        y8_fail("pump",rc,0,0,rc);
    y8_mask();
    y8_errors("offline");
#endif
    y7_offline(rc);
    return 0;
}

static int y7_publish(void)
{
    struct Scsi_Host *host = adapter->host;
    struct task_struct *thread;
    int rc;

    if (y5_stage("scsi-host") || !y7_live()) return -ECANCELED;
    host->can_queue = host->cmd_per_lun = min_t(int,Y7_DEPTH,shared_depth ?: Y7_DEPTH);
    y2q_ufs_note("slots=%d lu0_depth=%u\n",host->can_queue,lu_depth[0]);
    host->nr_maps = 1;
    host->max_id = 1;
    host->max_channel = 0;
    host->max_lun = 4;
    host->max_cmd_len = 16;
    if (host->hostt != &y7_template) return -EINVAL;
    rc = scsi_add_host(host,adapter->dev);
    if (rc) return rc;
    adapter->scsi_host_added = true;
    thread = kthread_create(y7_pump,NULL,"y2q-ufs-ro");
    if (IS_ERR(thread)) return PTR_ERR(thread);
    kthread_bind(thread,raw_smp_processor_id());
#ifdef Y8_PROBE
    rc = y8_enable();
    if (rc) {
        y8_mask();
        kthread_stop(thread);
        return rc;
    }
#endif
    published = true;
    wake_up_process(thread);
    for (int lu = 0; lu < 4; lu++) {
        static const char *const names[] = {"sd0","sd1","sd2","sd3"};
        if (y5_stage(names[lu]) || READ_ONCE(fault_rc)) return -ECANCELED;
        rc = scsi_add_device(host,0,0,lu);
        if (rc) return rc;
    }
    return 0;
}

/* SPDX-License-Identifier: GPL-2.0-only
 * S2 only. Paired builds bind a fixed immutable RAM child.
 * Standalone lab builds bind PID 1. No hotplug, other writers or PM.
 * Only conventional UTRL is supported for writes. MCQ stays read-only.
 */
#include <crypto/sha2.h>
#include <linux/file.h>
#include "gate.h"
#include "pair.h"

static DEFINE_SPINLOCK(s2_lock);
static struct l2_gate s2;
static struct file *s2_part;
static struct scsi_device *s2_lu;
static unsigned long s2_pending;
static unsigned int s2_sent, s2_denied, s2_failed;
static bool s2_tried;
#ifdef S2_PAIR
#include "owner.inc"
#else
#define s2_bad(reason, bad) (bad)
#endif

/* A timeout can bypass normal completion. Never clear the pending bit
 * on its behalf, and block later tags at the same lock as the doorbell. */
static void s2_stop(void)
{
    unsigned long flags;
    spin_lock_irqsave(&s2_lock, flags);
    if (s2_part) {
        (void)s2_bad(137, true);
        s2_failed++;
        s2.until = 0;
    }
    spin_unlock_irqrestore(&s2_lock, flags);
}

/* Bind the physical partition object, not a by-name link or a major number.
 * Retain a reference to its file while the window exists. */
static bool s2_geometry(struct block_device *p)
{
    struct gendisk *d = p->bd_disk;
    return bdev_partno(p) == 41 && xa_load(&d->part_tbl, 41) == p &&
        d->queue == s2_lu->request_queue && bdev_logical_block_size(p) == 4096 &&
        get_capacity(d) == 62305280ULL * 8 &&
        get_start_sect(p) == G0Q_GATE_NATIVE_FIRST * 8 &&
        bdev_nr_sectors(p) == (G0Q_GATE_NATIVE_LAST + 1 - G0Q_GATE_NATIVE_FIRST) * 8;
}

static bool s2_match(struct file *file, u64 lba, size_t bytes, const u8 expected[32])
{
    unsigned int order = get_order(bytes);
    void *buf = (void *)__get_free_pages(GFP_KERNEL, order);
    struct kvec kv = { .iov_base = buf, .iov_len = bytes };
    struct iov_iter iter;
    struct kiocb io;
    u8 digest[32];
    bool ok;
    if (!buf) return false;
    init_sync_kiocb(&io, file);
    io.ki_flags |= IOCB_DIRECT;
    io.ki_pos = lba * 4096;
    iov_iter_kvec(&iter, ITER_DEST, &kv, 1, bytes);
    ok = vfs_iocb_iter_read(file, &io, &iter) == bytes;
    if (ok) sha256(buf, bytes, digest);
    free_pages((unsigned long)buf, order);
    return ok && !memcmp(digest, expected, 32);
}

static int s2_begin(unsigned int disk_fd, unsigned int part_fd)
{
    struct file *disk, *part;
    struct block_device *p;
    unsigned long flags;
    u64 now;
    int rc = -ESTALE;
    if (s2_bad(108, s2_tried || !s2_lu)) return -EPERM;
    s2_tried = true;
    disk = fget(disk_fd);
    part = fget(part_fd);
    if (s2_bad(109, !disk || !part || !S_ISBLK(file_inode(disk)->i_mode) ||
        !S_ISBLK(file_inode(part)->i_mode))) goto out;
    p = file_bdev(part);
    if (s2_bad(110, file_bdev(disk) != p->bd_disk->part0) ||
        s2_bad(111, !s2_geometry(p)) ||
#ifdef S2_PAIR
        !s2_ready(p) ||
#endif
        s2_bad(112, !bdev_read_only(p) || !bdev_read_only(file_bdev(disk))) ||
        s2_bad(113, !s2_match(disk, 0, 6*4096, primary)) ||
        s2_bad(114, !s2_match(disk, 62305271, 9*4096, secondary))) goto out;
    spin_lock_irqsave(&s2_lock, flags);
    now = ktime_get_boottime_ns();
    if (!s2_bad(115, !s2_geometry(p)) &&
#ifdef S2_PAIR
        s2_ready(p) &&
#endif
        !s2_bad(116, s2_denied || s2_failed || atomic_read(&g0q_gate.scsi_refused)) &&
        !s2_bad(117, !l2_open(&s2, now, now+60000000000ULL))) {
        s2_part = part;
        part = NULL;
        rc = 0;
    }
    spin_unlock_irqrestore(&s2_lock, flags);
out:
    if (part) fput(part);
    if (disk) fput(disk);
    return rc;
}

static int s2_control(const char *val, const struct kernel_param *kp)
{
    unsigned int d, p;
    unsigned long flags;
    struct file *drop = NULL;
    int rc = -EPERM;
    u64 now;
#ifdef S2_PAIR
    if (current != READ_ONCE(s2_owner) || !s2_alive()) return rc;
#ifdef PAIR_PCI_TEST
    if (sscanf(val, "fixture %u %u", &d, &p) == 2) return s2_vm_hold(d, p);
#endif
#else
    if (current->pid != 1) return rc;
#endif
    if (sscanf(val, "begin %u %u", &d, &p) == 2) return s2_begin(d, p);
    spin_lock_irqsave(&s2_lock, flags);
    now = ktime_get_boottime_ns();
#ifdef S2_PAIR
    if (sysfs_streq(val, "drained") && s2_part && !s2_failed &&
        !s2_drained && !s2_pending && !s2_denied && s2.flushes == 1 &&
        !s2.blocks && l2_nonce_room(&s2, now) && s2_ready(file_bdev(s2_part))) {
        s2_drained = true;
        rc = 0;
    }
#endif
    if (sysfs_streq(val, "reserve") &&
#ifdef S2_PAIR
        s2_drained &&
#endif
        s2_part && !s2_failed && !s2_denied &&
        !atomic_read(&g0q_gate.scsi_refused) && l2_nonce_room(&s2, now))
        rc = 0;
    if (sysfs_streq(val, "end")) {
        if (s2_part && now < s2.until && s2.blocks && s2.flushes &&
#ifdef S2_PAIR
            s2_drained && s2.flushes >= 2 &&
#endif
            !s2_pending && !s2_failed && !s2_denied && !atomic_read(&g0q_gate.scsi_refused))
            rc = 0;
        s2.until = 0;
        s2.spent = 1;
        drop = s2_part;
        s2_part = NULL;
    }
    spin_unlock_irqrestore(&s2_lock, flags);
    if (drop) fput(drop);
    return rc;
}

static int s2_counts(char *buf, const struct kernel_param *kp)
{
    unsigned long flags;
    int n;
    spin_lock_irqsave(&s2_lock, flags);
#ifdef S2_PAIR
    n = sysfs_emit(buf, "%u %u %u %u %lu %u %u %u\n", s2_sent, s2.blocks, s2.flushes,
                   s2_denied, s2_pending, s2_failed, atomic_read(&g0q_gate.scsi_refused),
                   READ_ONCE(s2_reason));
#else
    n = sysfs_emit(buf, "%u %u %u %u %lu %u %u\n", s2_sent, s2.blocks, s2.flushes,
                   s2_denied, s2_pending, s2_failed, atomic_read(&g0q_gate.scsi_refused));
#endif
    spin_unlock_irqrestore(&s2_lock, flags);
    return n;
}
static const struct kernel_param_ops s2_ops = { .set=s2_control, .get=s2_counts };
module_param_cb(window, &s2_ops, NULL, 0600);

static bool s2_candidate(const struct scsi_cmnd *cmd)
{
    u8 op = cmd->cmnd[0];
    return ((op == 0x2a || op == 0x35) && cmd->cmd_len == 10) ||
           ((op == 0x8a || op == 0x91) && cmd->cmd_len == 16);
}

/* Called under outstanding_lock. Keep s2_lock through the actual doorbell.
 * The caller has compared the composed CDB, LUN and transfer length. */
static bool s2_ring(struct ufs_hba *hba, struct scsi_cmnd *cmd)
{
    struct request *rq = scsi_cmd_to_rq(cmd);
    struct ufshcd_lrb *lrb = scsi_cmd_priv(cmd);
    struct utp_upiu_req *u = lrb->ucd_req_ptr;
    bool write = u->sc.cdb[0] == 0x2a || u->sc.cdb[0] == 0x8a;
    struct block_device *p;
    bool ok = false;
    spin_lock(&s2_lock);
#ifdef S2_PAIR
    if (s2_bad(120, !s2_alive() || (write && !s2_drained))) goto out;
#endif
    if (s2_bad(121, !s2_part || s2_failed || s2_denied || atomic_read(&g0q_gate.scsi_refused)) ||
        s2_bad(122, cmd->device != s2_lu || cmd->device->lun || u->header.lun) ||
        s2_bad(123, cmd->retries) ||
        s2_bad(124, rq->tag < 0 || rq->tag >= 32 || (s2_pending & BIT(rq->tag))))
        goto out;
    p = file_bdev(s2_part);
    if (s2_bad(125, rq->q != p->bd_disk->queue || !s2_geometry(p)) ||
#ifdef S2_PAIR
        s2_bad(126, write && bdev_read_only(p)) ||
#endif
        s2_bad(127, req_op(rq) != (write ? REQ_OP_WRITE : REQ_OP_FLUSH)) ||
        s2_bad(128, write && (!rq->bio || rq->bio->bi_bdev != p)) ||
        s2_bad(129, cmd->sc_data_direction != (write ? DMA_TO_DEVICE : DMA_NONE)) ||
        s2_bad(130, (u->header.flags & ~UPIU_CMD_FLAGS_CP) != (write ? UPIU_CMD_FLAGS_WRITE : 0)) ||
        s2_bad(131, lrb->utr_descriptor_ptr->header.data_direction !=
            (write ? UTP_HOST_TO_DEVICE : UTP_NO_DATA_TRANSFER)) ||
        s2_bad(132, u->header.data_segment_length || u->header.ehs_length) ||
        s2_bad(133, !l2_admit(&s2, ktime_get_boottime_ns(), 1, u->header.lun, u->sc.cdb,
                  cmd->cmd_len, write ? L2_OUT : L2_NONE, scsi_bufflen(cmd))))
        goto out;
    cmd->allowed = 0;
    s2_pending |= BIT(rq->tag);
    s2_sent++;
    __set_bit(rq->tag, &hba->outstanding_reqs);
    ufshcd_writel(hba, BIT(rq->tag), REG_UTP_TRANSFER_REQ_DOOR_BELL);
    ok = true;
out:
    if (!ok) s2_denied++;
    spin_unlock(&s2_lock);
    return ok;
}

static void s2_complete(struct scsi_cmnd *cmd)
{
    unsigned long flags;
    int tag = scsi_cmd_to_rq(cmd)->tag;
    if (!s2_candidate(cmd)) return;
    spin_lock_irqsave(&s2_lock, flags);
    if (s2_bad(134, tag < 0 || tag >= 32 || !(s2_pending & BIT(tag))) ||
        s2_bad(135, cmd->result) || s2_bad(136, scsi_get_resid(cmd))) s2_failed++;
    if (tag >= 0 && tag < 32) s2_pending &= ~BIT(tag);
    spin_unlock_irqrestore(&s2_lock, flags);
}

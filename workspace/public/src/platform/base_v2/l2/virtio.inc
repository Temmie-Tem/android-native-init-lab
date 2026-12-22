/* VM only. Inject into a disposable virtio_blk.c at its common single/batch
 * submission point. One queue, one disk. Model LU0 with READ/WRITE(16).
 * These test controls are never part of a handset module. */
#include <linux/arm-smccc.h>
#include <uapi/linux/psci.h>
#include <linux/unaligned.h>
#include "policy.h"
#include "gate.h"

static DEFINE_SPINLOCK(l2_lock);
static struct l2_gate gate;
static bool selected;
static unsigned int cut, events, refused, pending, failures;
module_param(cut, uint, 0);

static int control(const char *val, const struct kernel_param *kp)
{
    unsigned long flags;
    int rc = -EPERM;
    if (current->pid != 1) return rc;
    spin_lock_irqsave(&l2_lock, flags);
    u64 now = ktime_get_boottime_ns();
    if (sysfs_streq(val, "select") && !selected && !refused && !failures) {
        selected = true;
        rc = 0;
    }
    if (sysfs_streq(val, "begin") && selected && !refused && !failures &&
        l2_open(&gate, now, now+60000000000ULL))
        rc = 0;
    if (sysfs_streq(val, "reserve") && !refused && !failures && l2_nonce_room(&gate, now))
        rc = 0;
    /* VM-only depletion after mount. T/C consume workload headroom.
     * X/K force the absolute deadline/block ceiling before teardown. */
    if (gate.until && val[0] && !val[1] && strchr("TCXK", val[0])) {
        if (*val == 'T') gate.until = min_t(u64, gate.until, now+10000000000ULL);
        if (*val == 'C') gate.blocks += 12288;
        if (*val == 'X') gate.until = now;
        if (*val == 'K') gate.blocks = 16384;
        rc = 0;
    }
    if (sysfs_streq(val, "end")) {
        if (now < gate.until && gate.blocks && gate.flushes && !pending && !failures && !refused)
            rc = 0;
        gate.until = 0;
        gate.spent = 1;
    }
    spin_unlock_irqrestore(&l2_lock, flags);
    return rc;
}

static int counts(char *buf, const struct kernel_param *kp)
{
    return sysfs_emit(buf, "%u %u %u %u %u %u\n", events, gate.blocks, gate.flushes,
                     refused, pending, failures);
}
static const struct kernel_param_ops controls = { .set = control, .get = counts };
module_param_cb(window, &controls, NULL, 0600);

static int admit(struct virtblk_req *vbr)
{
    struct request *req = blk_mq_rq_from_pdu(vbr);
    u64 sector = le64_to_cpu(vbr->out_hdr.sector), lba = sector >> 3;
    u32 bytes = blk_rq_bytes(req), n = bytes >> 12;
    unsigned char cmd[16] = {0};
    enum l2_direction dir;
    if ((sector & 7) || (bytes & 4095)) return 0;
    switch (le32_to_cpu(vbr->out_hdr.type)) {
    case VIRTIO_BLK_T_IN:
        /* Fixed PMBR, primary and secondary geometry reads only. */
        if (!selected) return n && ((lba < 6 && n <= 6-lba) ||
                  (lba >= 62305271 && lba < 62305280 && n <= 62305280-lba));
        cmd[0] = 0x88; dir = L2_IN; break;
    case VIRTIO_BLK_T_OUT: cmd[0] = 0x8a; dir = L2_OUT; break;
    case VIRTIO_BLK_T_FLUSH: cmd[0] = 0x91; dir = L2_NONE; break;
    default: return 0;
    }
    put_unaligned_be64(lba, cmd+2);
    put_unaligned_be32(n, cmd+10);
    if (!l2_admit(&gate, ktime_get_boottime_ns(), gate.until != 0, 0, cmd, 16, dir, bytes))
        return 0;
    /* No sync, unmount or guest shutdown path at a simulated loss of power. */
    if (dir != L2_IN && ++events == cut) {
        /* Tag the VM's PSCI trace so a panic/reset cannot pass as this cut. */
        struct arm_smccc_res res;
        arm_smccc_hvc(PSCI_0_2_FN_SYSTEM_RESET, events, cmd[0], 0x4c32, 0, 0, 0, 0, &res);
        return 0;
    }
    return 1;
}

static void completed(blk_status_t status)
{
    unsigned long flags;
    spin_lock_irqsave(&l2_lock, flags);
    pending--;
    if (status) failures++;
    spin_unlock_irqrestore(&l2_lock, flags);
}

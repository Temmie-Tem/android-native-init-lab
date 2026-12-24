// SPDX-License-Identifier: GPL-2.0-only
#include <linux/kthread.h>
#include <linux/umh.h>
#include <linux/bio.h>
#include <scsi/scsi.h>
#include <scsi/scsi_cmnd.h>
#include <scsi/scsi_device.h>
#include <scsi/scsi_host.h>
#include <ufs/ufshcd.h>
#include "inventory6.h"
#include "gate7.inc"
#include "reply_log.inc"

#ifdef Y9
#define Y7_DEPTH 32
#else
#define Y7_DEPTH 4
#endif
#define Y7_CHUNK SZ_128K
static_assert(PAGE_SIZE == 4096);
struct y7_slot {
    u8 *ucd, *data;
    dma_addr_t ucdbus, databus;
    ktime_t deadline, start;
    struct y7_io io;
    struct scsi_cmnd *cmd;
};
static struct y7_slot slots[Y7_DEPTH];
static struct ufs_hba *adapter;
static bool started, published;
static unsigned int active, submitted, peak;
static int fault_rc;
static u8 shared_depth, lu_depth[4];
static DEFINE_SPINLOCK(queue_lock);
static DECLARE_WAIT_QUEUE_HEAD(queued);
static struct scsi_cmnd *pending[Y7_DEPTH];
static unsigned int waiting;
static atomic_t expired = ATOMIC_INIT(0);
int y5_stage(const char *);
extern int y5_isolate(void);

static int y7_alloc(struct device *dev)
{
    int rc = reply_log_init();
    if (rc) return rc;
    if (dma_set_mask_and_coherent(dev, DMA_BIT_MASK(32)))
        return -ERANGE;
    x.slot.list = dma_alloc_coherent(dev, PAGE_SIZE, &x.slot.list_dma, GFP_KERNEL);
    if (!x.slot.list || !x.slot.list_dma || !IS_ALIGNED(x.slot.list_dma,PAGE_SIZE) ||
        !y4_mapped(dev,x.slot.list,x.slot.list_dma))
        return -EFAULT;
    memset(x.slot.list,0,PAGE_SIZE);
    for (int t = 0; t < Y7_DEPTH; t++) {
        struct y7_slot *s = &slots[t];
        s->ucd = dma_alloc_coherent(dev,PAGE_SIZE,&s->ucdbus,GFP_KERNEL);
        s->data = dma_alloc_coherent(dev,Y7_CHUNK,&s->databus,GFP_KERNEL);
        if (!s->ucd || !s->data || !s->ucdbus || !s->databus ||
            !IS_ALIGNED(s->ucdbus | s->databus,PAGE_SIZE) ||
            !y4_mapped(dev,s->ucd,s->ucdbus))
            return -EFAULT;
        for (int off = 0; off < Y7_CHUNK; off += PAGE_SIZE)
            if (!y4_mapped(dev,s->data+off,s->databus+off))
                return -EFAULT;
        memset(s->ucd,0,PAGE_SIZE);
    }
    dma_wmb();
    return 0;
}

static bool y7_live(void)
{
    return !READ_ONCE(fault_rc) && !atomic_read(&expired) && y2q_permit() &&
           swap_controls(&x,1,true) && swap_base(&x,x.slot.list_dma) &&
           !(readl(x.base+REG_UTP_TRANSFER_REQ_DOOR_BELL) & ~active);
}

#ifdef Y8_PROBE
#include "irq8.inc"
#endif

/* Sole owner before registration, then one pinned data-plane thread.
 * Neither hardware nor firmware ever gets a pointer to an sd request page. */
static int y7_ring(unsigned int t, struct y7_io io, const u8 *cdb, u8 len)
{
    struct y7_slot *s = &slots[t];
    u8 *d = x.slot.list + t*32, *u = s->ucd;
    void __iomem *b = x.base;

#ifdef Y8_PROBE
    unsigned long flags;
#endif
    if (active & BIT(t) || !y7_live() || len > 16 || io.bytes > Y7_CHUNK)
        return -EIO;
    memset(d,0,32);
    memset(u,0,PAGE_SIZE);
    memset(u+512,0xff,512);
    d[3] = UTP_CMD_TYPE_UFS_STORAGE << 4;
#ifdef Y8_PROBE
    if (published) d[3] |= 1; /* UTRD.I, bypass aggregation */
#endif
    d[8] = OCS_INVALID_COMMAND_STATUS;
    put_unaligned_le64(s->ucdbus,d+16);
    put_unaligned_le16(512/4,d+24);
    put_unaligned_le16(512/4,d+26);
    u[3] = t;
    if (io.op == Y_UNIT || io.op == Y_DEVICE) {
        u[0] = UPIU_TRANSACTION_QUERY_REQ;
        u[5] = 1;
        u[12] = UPIU_QUERY_OPCODE_READ_DESC;
        u[13] = io.op == Y_UNIT ? QUERY_DESC_IDN_UNIT : QUERY_DESC_IDN_DEVICE;
        u[14] = io.lu;
        put_unaligned_be16(255,u+18);
        if (inject("rpmb")) u[14] = 0xc4;
    } else if (io.op == Y_SET || io.op == Y_POLL) {
        u[0] = UPIU_TRANSACTION_QUERY_REQ;
        u[5] = io.op == Y_SET ? 0x81 : 1;
        u[12] = io.op == Y_SET ? UPIU_QUERY_OPCODE_SET_FLAG : UPIU_QUERY_OPCODE_READ_FLAG;
        u[13] = 1;
    } else if (io.op != Y_NOP) {
        u[0] = UPIU_TRANSACTION_COMMAND;
        u[2] = io.lu;
        memcpy(u+16,cdb,len);
    }
    if (io.bytes) {
        u[1] = 0x40;
        put_unaligned_be32(io.bytes,u+12);
        d[3] |= 4;
        put_unaligned_le16(1,d+28);
        put_unaligned_le16(1024/4,d+30);
        put_unaligned_le64(s->databus,u+1024);
        put_unaligned_le32(io.bytes-1,u+1036);
    }
#if FIXTURE
    if (io.op == Y_SET && inject("attr")) u[12] = 4;
    if (io.op == Y_SET && inject("purge")) u[13] = 6;
    if (published && io.op == Y_READ) {
        if (inject("write")) u[16] = 0x2a;
        if (inject("wlun")) u[2] = 0xd0;
        if (inject("prdt")) u[1024] ^= 1;
        if (inject("direction")) d[3] = 0x12;
    }
    if (inject("normal") && io.op != Y_NOP && submitted < 128) {
        u8 *op = u + (io.op <= Y_UNIT ? 12 : 16);
        u8 saved = *op;
        for (int i = 0; i < 256; i++) {
            if (i == saved) continue;
            *op = i;
            if (y7_gate(&io,t,started,published,d,u,s->ucdbus,s->databus))
                return -EINVAL;
        }
        *op = saved;
        pr_info("U7 sweep kind=%d refused=255\n",io.op);
    }
#endif
    s->io = io;
    s->start = ktime_get();
    s->deadline = ktime_add_ms(s->start,io.op == Y_NOP ? 250 : 1000);
    if (!y7_live() || !y7_gate(&io,t,started,published,d,u,s->ucdbus,s->databus)) {
#ifdef Y8_PROBE
        pr_info("U8 refuse check=wire measured=0 limit=1 op=%u tag=%u lu=%u type=%x opcode=%x direction=%x bytes=%u\n",
            io.op,t,io.lu,u[0],u[0]==0x16 ? u[12] : u[16],d[3],io.bytes);
#endif
        return -EPERM;
    }
    if (io.op == Y_SET) started = true;
    submitted++;
#ifdef Y8_PROBE
    spin_lock_irqsave(&y8_irq_lock,flags);
#endif
    active |= BIT(t);
    WRITE_ONCE(peak,max(READ_ONCE(peak),hweight32(active)));
    dma_wmb();
    writel(BIT(t),b+REG_UTP_TRANSFER_REQ_DOOR_BELL);
#ifdef Y8_PROBE
    spin_unlock_irqrestore(&y8_irq_lock,flags);
#endif
#if FIXTURE
    model_delay(u);
#endif
    return 0;
}

static int y7_judge(struct y7_slot *s, u8 *r, u16 n, unsigned int t, struct reply_info *info)
{
    const struct y7_io *io = &s->io;
    int rc = 0;

    /* A command response carries its own flags (underflow), judged below. */
    if (x.slot.list[32*t+8] || (io->op < Y_TUR && r[1]) ||
        r[2] != (io->op >= Y_TUR ? io->lu : 0) || r[3] != t || r[8])
        return -EPROTO;
    if (io->op == Y_NOP)
        /* Byte 9 (device information) is logged, not refused. */
        return r[0] == 0x20 && !memchr_inv(r+1,0,8) && !r[10] && !r[11] ? 0 : -EPROTO;
    if (io->op <= Y_POLL) {
        if (r[0] != 0x36 || r[6] || r[7] || n || r[12] != (io->op == Y_SET ? 6 : 5) ||
            r[13] != 1 || r[14] || r[15]) return -EPROTO;
        if (io->op == Y_POLL) {
            u32 v = get_unaligned_be32(r+20);
            return v <= 1 ? (int)v : -EPROTO;
        }
        return 0;
    }
    if (io->op == Y_DEVICE || io->op == Y_UNIT) {
        u8 *p = r+32;
        bool unit = io->op == Y_UNIT;
        bool body = !r[6] && !r[7] && n >= (unit ? 19 : 34) && p[0] == n &&
                    p[1] == r[13];

        /* Header echoes are protocol. The unit body carries identity (index,
         * block size, block count) and must be readable. Everything else in
         * a descriptor (enable state, LU count, vendor fields, queue depth
         * when absent) is logged by the reply log and decides nothing. */
        if (r[0] != 0x36 || r[12] != 1 || r[13] != (unit ? 2 : 0) ||
            r[14] != io->lu || r[15] || n > 255 ||
            get_unaligned_be16(r+18) != n) return -EPROTO;
        pr_info("U7 descraw idx=%u lu=%u n=%u body=%d %*phN\n",r[13],io->lu,n,body,
                min_t(int,16,n),p);
        if (!unit) {
            shared_depth = body ? p[33] : 0;
        } else {
            if (!body) return -EPROTO;
            if (p[2] != io->lu || p[10] != 12 ||
                get_unaligned_be64(p+11) != blocks[io->lu]) return -ERANGE;
            /* bLUQueueDepth 0 means the shared queue. Without either value
             * the controller's own slot count is the only limit. */
            lu_depth[io->lu] = p[6] ?: shared_depth ?: Y7_DEPTH;
        }
        return 0;
    }
    rc = scsi_reply(r,io->bytes,info);
    /* A unit attention before publication is cleared by its report: the
     * caller reissues the same gated command. After publication the disk
     * driver owns retries, and this transport has no way to hand it sense.
     * Offline, as before. */
    if (rc == -EAGAIN && published) return -EIO;
    if (rc) return rc;
    if (io->op == Y_CAP && (get_unaligned_be64(s->data) != blocks[io->lu]-1 ||
                            get_unaligned_be32(s->data+8) != 4096))
        rc = -ERANGE;
    /* INQUIRY data belongs to the disk driver, which decides what to attach.
     * Log the type bytes only (no vendor or product strings). */
    if (io->op == Y_INQ)
        pr_info("U7 inquiry type=%02x flags=%02x version=%02x len=%02x\n",
                s->data[0],s->data[1],s->data[2],s->data[4]);
    if (io->bytes && !rc && s->cmd &&
        scsi_sg_copy_from_buffer(s->cmd,s->data,io->bytes) != io->bytes)
        rc = -EFAULT;
    return rc;
}

static int y7_finish(unsigned int t)
{
    struct y7_slot *s = slots+t;
    u8 *r = s->ucd+512;
    struct reply_info info = NO_SENSE_FIELDS;
    int rc;

    if (!y7_live()) return -ENOLINK;
    if (ktime_compare(ktime_get(),s->deadline) >= 0) {
#ifdef Y8_PROBE
        pr_info("U8 refuse check=transfer_us measured=%lld limit_lt=%lld slot=%u\n",
                ktime_us_delta(ktime_get(),s->start),ktime_us_delta(s->deadline,s->start),t);
#endif
        return -ETIMEDOUT;
    }
    if (readl(x.base+REG_UTP_TRANSFER_REQ_DOOR_BELL) & BIT(t)) return -EINPROGRESS;
    dma_rmb();
    if (!y7_live()) return -ENOLINK;
#ifdef Y8_PROBE
    y8_reap(t);
#else
    active &= ~BIT(t);
#endif
#if FIXTURE
    if (!x.slot.list[32*t+8]) model_reply(r,s->ucd,s->io.bytes,s->data);
#endif
    rc = y7_judge(s,r,get_unaligned_be16(r+10),t,&info);
    reply_log(r,&info,x.slot.list[32*t+8],s->io.op,rc,ktime_us_delta(ktime_get(),s->start));
    return rc;
}

static int y7_once(enum y7_op op, u32 lu)
{
    static const u8 tur[6] = {};
    static const u8 cap[16] = {0x9e,0x10,[13]=32};
    static const u8 read1[10] = {0x28,[5]=1,[8]=1};
    const u8 *cdb = op==Y_CAP ? cap : op==Y_READ ? read1 : tur;
    int rc = y7_ring(0,(struct y7_io){op,lu,op==Y_READ,
                     op==Y_CAP ? 32 : op==Y_READ ? 4096 : 0},cdb,
                     op==Y_CAP ? 16 : op==Y_READ ? 10 : 6);
    if (rc) return rc;
    while ((rc=y7_finish(0)) == -EINPROGRESS) usleep_range(25,50);
    return rc;
}

/* One unit attention clears when reported and the command did not run.
 * Reissue the same gated command at most twice (six per link), each time
 * behind a stage receipt. Reads change nothing on the device. */
static unsigned int ua_total;
static int y7_retry(enum y7_op op, u32 lu)
{
    for (unsigned int n = 0;; n++) {
        int rc = y7_once(op,lu);
        if (rc != -EAGAIN) return rc;
        if (n == 2 || ua_total == 6) return -EIO;
        ua_total++;
        if (y5_stage(op == Y_TUR ? "tur-ua" : "ua")) return -ECANCELED;
    }
}

static int y7_init_link(void)
{
    int rc;
    u8 hash[32];

    /* Acknowledge only known inherited indications before the first UTP.
     * Any new UE, changed controller, unknown tag or timeout poisons the run. */
    if (!swap_ready(&x,x.slot.list_dma,1,false) || !y2q_permit()) return -EBUSY;
    writel(x.is,x.base+REG_INTERRUPT_STATUS);
    x.is = 0;
    if (!swap_ready(&x,x.slot.list_dma,1,false)) return -EIO;
    if (y5_stage("nop")) return -ECANCELED;
    rc = y7_once(Y_NOP,0);
    if (rc) return rc;
    if (y5_stage("init-set")) return -ECANCELED;
    rc = y7_once(Y_SET,0);
    if (rc) return rc;
    if (y5_stage("init-poll")) return -ECANCELED;
    for (int n = 0; n < 100; n++) {
        rc = y7_once(Y_POLL,0);
        if (rc <= 0) break;
        /* The device has 1500 ms to clear fDeviceInit (UFS 3.x, ufshcd). */
        usleep_range(10000,15000);
    }
    if (rc) return rc < 0 ? rc : -ETIMEDOUT;
    if (y5_stage("queue-depth")) return -ECANCELED;
    rc = y7_once(Y_DEVICE,0);
    if (rc) return rc;
    for (int lu = 0; lu < 4; lu++) {
        static const char *const names[] = {"lu0","lu1","lu2","lu3"};
        if (y5_stage(names[lu])) return -ECANCELED;
        rc = y7_once(Y_UNIT,lu);
        if (rc) return rc;
        rc = y7_retry(Y_TUR,lu);
        if (rc) return rc;
        rc = y7_retry(Y_CAP,lu);
        if (rc) return rc;
    }
    if (y5_stage("identity")) return -ECANCELED;
    rc = y7_retry(Y_READ,0);
    if (rc) return rc;
    sha256(slots[0].data,4096,hash);
    if (memcmp(hash,pins[0],32)) return -ESTALE;
    y2q_ufs_note("geometry=4 identity=ok\n");
    return 0;
}

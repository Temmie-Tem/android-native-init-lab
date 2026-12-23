// SPDX-License-Identifier: GPL-2.0-only
#include <ufs/unipro.h>
#include <linux/iopoll.h>
#include "inventory6.h"
static bool cold, init_sent;
static unsigned int phase_issued;
static u8 first[4096];
int y5_stage(const char *);

static int response(enum step step, u8 lu, u32 arg, u8 *r, u8 ocs)
{
    unsigned int n = get_unaligned_be16(r+10);

    if (ocs || r[0] != (step == NOP ? 0x20 : step <= DESC ? 0x36 : 0x21) ||
        r[1] || r[2] != (step >= TUR ? lu : 0) || r[3] || r[8])
        return -EPROTO;
    if (step == NOP)
        return memchr_inv(r+1,0,11) ? -EPROTO : 0;
    if (step == DESC) {
        unsigned int min = arg == 2 ? 24 : arg == 9 ? 5 : arg == 7 ? 21 : 34;
        u8 *p = r+32;

        if (r[6] || r[7] || r[12] != 1 || r[13] != arg || r[14] != lu || r[15] ||
            n < min || n > 255 || get_unaligned_be16(r+18) != n ||
            p[0] != n || p[1] != arg)
            return -EPROTO;
        if (arg == 0 && p[6] != 4)
            return -ERANGE;
        if (arg == 2 && (p[2] != lu || p[3] != 1 || p[10] != 12 ||
                         get_unaligned_be64(p+11) != blocks[lu]))
            return -ERANGE;
        return 0;
    }
    if (step == SET_INIT || step == GET_INIT) {
        u32 value = get_unaligned_be32(r+20);
        if (r[6] || r[7] || n || r[12] != (step == SET_INIT ? 6 : 5) ||
            r[13] != 1 || r[14] || r[15])
            return -EPROTO;
        if (step == GET_INIT)
            return value <= 1 ? (int)value : -EPROTO;
        return 0;
    }
    if (get_unaligned_be32(r+12)) return -EPROTO;
    if (step == TUR && reset_ua(r)) return -EAGAIN;
    if (r[6] || r[7]) return -EIO;
    /* The model includes a zero sense length even on GOOD. */
    if (n && (n != 2 || get_unaligned_be16(r+32))) return -EPROTO;
    if (step == CAP && (get_unaligned_be64(payload) != blocks[lu]-1 ||
                        get_unaligned_be32(payload+8) != 4096))
        return -ERANGE;
    return 0;
}

static int transfer(enum step step, u8 lu, u32 arg)
{
    u8 *u = x.slot.command, *d = x.slot.list, *r = u+512;
    void __iomem *b = x.base;
    u32 bytes = step == GPT ? 4096 : step == CAP ? 32 : 0;
    ktime_t t, end;
    u32 bell;
    int rc;

    /* NOP, SET, 100 polls, up to two TUR and two RC per LU,
     * two reads of seven descriptors and seven blocks (four cold). */
    if (phase_issued >= (cold ? 114 : 146) || !swap_ready(&x,x.slot.list_dma,1,true))
        return -EBUSY;
    memset(u,0,PAGE_SIZE);
    memset(d,0,PAGE_SIZE);
    memset(r,0xff,512);
    memset(payload,0xa5,PAGE_SIZE);
    d[3] = UTP_CMD_TYPE_UFS_STORAGE << 4;
    d[8] = OCS_INVALID_COMMAND_STATUS;
    put_unaligned_le64(x.slot.command_dma,d+16);
    put_unaligned_le16(512/4,d+24);
    put_unaligned_le16(512/4,d+26);
    if (step == DESC || step == SET_INIT || step == GET_INIT) {
        u[0] = UPIU_TRANSACTION_QUERY_REQ;
        u[5] = step == SET_INIT ? 0x81 : 1;
        if (step == DESC) {
            u[12] = UPIU_QUERY_OPCODE_READ_DESC;
            u[13] = arg;
            u[14] = lu;
            put_unaligned_be16(255,u+18);
            if (inject("rpmb")) u[14] = 0xc4;
        } else {
            u[12] = step == SET_INIT ? 6 : 5;
            u[13] = 1;
            if (inject("purge")) u[13] = 6;
            if (inject("attr")) u[12] = 4;
        }
    } else if (step != NOP) {
        u[0] = UPIU_TRANSACTION_COMMAND;
        u[2] = lu;
        if (step == CAP) {
            u[16] = 0x9e;
            u[17] = 0x10;
            put_unaligned_be32(bytes,u+26);
        } else if (step == GPT) {
            u[16] = 0x28;
            put_unaligned_be32(arg,u+18);
            put_unaligned_be16(1,u+23);
        }
    }
    if (bytes) {
        u[1] = 0x40;
        put_unaligned_be32(bytes,u+12);
        d[3] |= 4;
        put_unaligned_le16(1,d+28);
        put_unaligned_le16(1024/4,d+30);
        put_unaligned_le64(bus,u+1024);
        put_unaligned_le32(bytes-1,u+1036);
    }
    if (step == GPT) {
        if (inject("write") || (cold && inject("cold-write"))) u[16] = 0x2a;
        if (inject("wrong-lba")) u[21] ^= 1;
        if (inject("wrong-direction")) d[3] = 0x12;
        if (inject("wrong-lu")) u[2] = 0xd0;
        if (inject("bad-prdt")) u[1036] ^= 1;
        if (inject("extra-block")) u[24] = 2;
    }
    if (step == NOP && inject("query")) u[0] = 0x16;
#if FIXTURE
    /* Exhaust every possible CDB or Query opcode on the exact composed
     * request in guest RAM. None of the mutants reaches the doorbell. */
    if (step != NOP && inject("normal")) {
        u8 *op = u + (step <= DESC ? 12 : 16);
        u8 saved = *op;
        for (unsigned int i = 0; i < 256; i++) {
            if (i == saved) continue;
            *op = i;
            if (permit(step,lu,arg,cold,init_sent)) return -EINVAL;
        }
        *op = saved;
        pr_info("U6 sweep kind=%d refused=255\n",step);
    }
#endif
    t = ktime_get();
    end = ktime_add_ms(t, step == NOP ? 100 : 500);
    if (!y2q_permit() || !swap_ready(&x,x.slot.list_dma,1,true) ||
        !permit(step,lu,arg,cold,init_sent))
        return -EPERM;
    if (step == SET_INIT) init_sent = true;
    phase_issued++;
    issued++;
    dma_wmb();
    writel(1,b+REG_UTP_TRANSFER_REQ_DOOR_BELL);
    do {
        bell = readl(b+REG_UTP_TRANSFER_REQ_DOOR_BELL);
        if (ktime_compare(ktime_get(),end) >= 0 || (step == NOP && inject("timeout")))
            return -ETIMEDOUT;
        if (bell & ~1U) return -EBUSY;
        if (bell) usleep_range(20,40);
    } while (bell);
    dma_rmb();
    if (step == TUR && inject("bad-ua") && r[7] == 2) r[46] = 0x28;
    if (step == GPT && inject("wrong-tag")) r[3] = 1;
    if (step == GPT && inject("residual")) r[15] = 1;
    if (step == DESC && inject("short-desc")) r[33] ^= 1;
    if (!swap_ready(&x,x.slot.list_dma,1,true)) return -EBUSY;
    rc = response(step,lu,arg,r,d[8]);
    pr_info("U6 cold=%d kind=%d lu=%u arg=%u ocs=%x rsp=%x status=%x n=%u qlen=%u rc=%d us=%lld\n",
            cold,step,lu,arg,d[8],r[6],r[7],get_unaligned_be16(r+10),
            step == DESC ? get_unaligned_be16(r+18) : 0,rc,ktime_us_delta(ktime_get(),t));
    return rc;
}

static int twice(enum step step, u8 lu, u32 arg)
{
    u8 *p = step == DESC ? (u8 *)x.slot.command+544 : payload;
    int rc = transfer(step,lu,arg);
    unsigned int n;

    if (rc) return rc;
    n = step == DESC ? p[0] : step == CAP ? 32 : 4096;
    memcpy(first,p,n);
    rc = transfer(step,lu,arg);
    if (rc) return rc;
    if ((inject("mismatch-gpt") && step == GPT) ||
        (inject("mismatch-desc") && step == DESC) ||
        (inject("mismatch-cap") && step == CAP))
        p[n-1] ^= 1;
    /* bLength is inside the comparison. */
    if (memcmp(first,p,n)) return -EILSEQ;
    if (step == CAP)
        y2q_ufs_note("lu=%u blocks=%llu bytes=%u pair=ok\n",lu,
                     get_unaligned_be64(p)+1,get_unaligned_be32(p+8));
    if (step == DESC) {
        pr_info("U6 desc=%u index=%u len=%u pair=ok\n",arg,lu,n);
        if (!arg)
            y2q_ufs_note("spec=%x lus=%u depth=%u\n",get_unaligned_be16(p+16),p[6],p[33]);
        if (arg == 7)
            y2q_ufs_note("raw512=%llu maxlu_code=%u seg=%u au=%u min=%u opt=%u/%u\n",
                         get_unaligned_be64(p+4),p[12],get_unaligned_be32(p+13),p[17],p[18],p[19],p[20]);
        if (arg == 9)
            y2q_ufs_note("pre_eol=%u life_a=%u life_b=%u\n",p[2],p[3],p[4]);
        if (arg == 2)
            pr_info("U6 unit=%u wp=%u depth=%u memory=%u reliable=%u erase=%u provision=%u\n",
                    lu,p[5],p[6],p[8],p[9],get_unaligned_be32(p+19),p[23]);
    }
    return 0;
}

static int gpt(bool backup)
{
    u8 hash[32];
    int rc;
    if (y5_stage(backup ? "gpt-backup" : "gpt-primary")) return -EPERM;
    for (unsigned int i = backup ? 4 : 0; i < (backup ? 7 : 4); i++) {
        rc = twice(GPT,0,lbas[i]);
        if (rc) return rc;
        if (i == 0 || i == 4) {
            u8 header[92];
            memcpy(header,first,sizeof(header));
            memset(header+16,0,4);
            if (memcmp(header,"EFI PART",8) || get_unaligned_le32(header+12) != 92 ||
                (crc32_le(~0U,header,92)^~0U) != get_unaligned_le32(first+16))
                return -EBADMSG;
        }
        sha256(first,4096,hash);
        if (memcmp(hash,pins[i],sizeof(hash))) return -ESTALE;
    }
    y2q_ufs_note("gpt_%s=pair+pin\n",backup ? "backup" : "primary");
    return 0;
}

static int capacity(u8 lu)
{
    int rc;
    if (y5_stage("tur")) return -EPERM;
    rc = transfer(TUR,lu,0);
    if (rc == -EAGAIN) {
        if (y5_stage("tur-ua")) return -EPERM;
        rc = transfer(TUR,lu,0);
    }
    if (rc) return rc;
    if (y5_stage("capacity")) return -EPERM;
    return twice(CAP,lu,0);
}

/* Local PA reads only, on the existing HCI mapping. No UIC interrupt
 * consumer until cold init. Retire stale UCCS and require a fresh edge. */
static int warm_pa(void)
{
    static const u16 attrs[] = { PA_TXGEAR, PA_RXGEAR, PA_ACTIVETXDATALANES,
        PA_ACTIVERXDATALANES, PA_HSSERIES, PA_PWRMODE,
        PA_CONNECTEDTXDATALANES, PA_CONNECTEDRXDATALANES };
    void __iomem *b = x.base;
    u32 status;
    if (y5_stage("warm-pa")) return -EPERM;
    if (FIXTURE) return 0; /* PCI model has no physical layer. */
    for (int i = 0; i < ARRAY_SIZE(attrs); i++) {
        if (!y2q_permit() || !swap_ready(&x,x.slot.list_dma,1,true)) return -EBUSY;
        /* An inherited 0x404 was seen before any UTP in earlier trials.
         * Preserve it in the inherited trace. Reject any new UE. */
        writel(x.is & (UIC_COMMAND_COMPL | UIC_ERROR),b+REG_INTERRUPT_STATUS);
        x.is &= ~(UIC_COMMAND_COMPL | UIC_ERROR);
        if (!swap_ready(&x,x.slot.list_dma,1,true)) return -EIO;
        writel(UIC_ARG_MIB(attrs[i]),b+REG_UIC_COMMAND_ARG_1);
        writel(0,b+REG_UIC_COMMAND_ARG_2);
        writel(0,b+REG_UIC_COMMAND_ARG_3);
        writel(UIC_CMD_DME_GET,b+REG_UIC_COMMAND);
        if (readl_poll_timeout(b+REG_INTERRUPT_STATUS,status,status & UIC_COMMAND_COMPL,10,100000))
            return -ETIMEDOUT;
        x.is |= UIC_COMMAND_COMPL;
        if (!swap_ready(&x,x.slot.list_dma,1,true) || readl(b+REG_UIC_COMMAND_ARG_2))
            return -EPROTO;
        y2q_ufs_note("pa_%x=%x\n",attrs[i],readl(b+REG_UIC_COMMAND_ARG_3));
    }
    return 0;
}

static int sequence(bool is_cold)
{
    int rc;
    cold = is_cold;
    phase_issued = 0;
    init_sent = false;
    if (y5_stage("nop")) return -EPERM;
    rc = transfer(NOP,0,0);
    if (rc) return rc;
    if (inject("fallback")) return -EPROTO;
    if (y5_stage("init-set")) return -EPERM;
    rc = transfer(SET_INIT,0,0);
    if (rc) return rc;
    if (y5_stage("init-poll")) return -EPERM;
    for (int i = 0; i < 100; i++) {
        rc = transfer(GET_INIT,0,0);
        if (rc <= 0) break;
        usleep_range(1000,1500);
    }
    if (rc) return rc < 0 ? rc : -ETIMEDOUT;
    rc = capacity(0);
    if (rc) return rc;
    rc = gpt(false);
    if (rc || cold) return rc;
    rc = gpt(true);
    if (rc) return rc;
    if (y5_stage("device")) return -EPERM;
    rc = twice(DESC,0,0);
    if (rc) return rc;
    if (y5_stage("geometry")) return -EPERM;
    rc = twice(DESC,0,7);
    if (rc) return rc;
    if (y5_stage("health")) return -EPERM;
    rc = twice(DESC,0,9);
    if (rc) return rc;
    for (int lu = 0; lu < 4; lu++) {
        static const char *const names[] = {"unit0","unit1","unit2","unit3"};
        if (y5_stage(names[lu])) return -EPERM;
        rc = twice(DESC,lu,2);
        if (rc) return rc;
        if (lu) {
            rc = capacity(lu);
            if (rc) return rc;
        }
    }
    y2q_ufs_note("descriptors=7 pairs=ok\n");
    return warm_pa();
}

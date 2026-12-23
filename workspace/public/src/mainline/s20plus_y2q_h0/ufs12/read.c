// SPDX-License-Identifier: GPL-2.0-only
/* One owned list after cold link. No host parameters, disk or discovery. */
#include <linux/crc32.h>
#include <linux/delay.h>
#include <linux/init.h>
#include <linux/of.h>
#include <linux/pci.h>
#include <linux/reboot.h>
#include <linux/unaligned.h>
#include <crypto/sha2.h>
#include <ufs/ufs.h>
#include <ufs/ufshci.h>
#include "pure.h"
#include "policy.h"
#include "slot.h"
#include "nop-list.h"
#include "header-sha.h"
#if IS_ENABLED(CONFIG_BLK_DEV_SD) || IS_ENABLED(CONFIG_SCSI_UFS_BSG) || IS_ENABLED(CONFIG_MODULES) || IS_ENABLED(CONFIG_RPMB)
#error "unexpected storage interface"
#endif
#define FIXTURE IS_ENABLED(CONFIG_USB_DUMMY_HCD)
extern void y2q_ufs_note(const char *fmt, ...) __printf(1,2);
extern bool y2q_permit(void);

enum step { NOP, SET_INIT, GET_INIT, TUR, CAP, GPT };
struct op { u16 len, bytes; u8 cdb[16]; };
static const struct op plan[] = {
    [NOP] = {},
    [TUR] = {6, 0, {}},
    [CAP] = {16, 32, {0x9e,0x10,[13]=32}},
    [GPT] = {10, 4096, {0x28,[5]=1,[8]=1}},
};
static struct y2q_swap x;
static u8 *payload;
static dma_addr_t bus;
static int issued;
#if FIXTURE
static char mode[24] = "normal";
static int __init scenario(char *arg)
{
    strscpy(mode, arg, sizeof(mode));
    return 1;
}
__setup("testcase=", scenario);
static bool inject(const char *id) { return !strcmp(mode, id); }

#else
#define inject(id) false
#endif

/* Check the complete wire image independently before the single doorbell. */
static bool permit(enum step step)
{
    const struct op *op = &plan[step];
    u8 *u = x.slot.command, *d = x.slot.list, *p = u+1024;
    u8 cmd[512] = {}, desc[32] = {}, prd[16] = {};

    if (step == SET_INIT || step == GET_INIT) {
        cmd[0] = 0x16;
        cmd[5] = step == SET_INIT ? 0x81 : 1;
        cmd[12] = step == SET_INIT ? 6 : 5;
        cmd[13] = 1;
        if (!ro_query(u) || !g0q_gate_devman_allowed(u))
            return false;
    } else if (step != NOP) {
        cmd[0] = 1;
        cmd[1] = op->bytes ? 0x40 : 0;
        put_unaligned_be32(op->bytes, cmd+12);
        memcpy(cmd+16, op->cdb, op->len);
        if (!g0q_gate_scsi_allowed(u+16, op->len, u[2]) ||
            !ro_scsi(u+16, op->len, u[2], u[1] == 0x40, !u[1], get_unaligned_be32(u+12)))
            return false;
    } else if (!ro_query(u) || !g0q_gate_devman_allowed(u))
        return false;
    desc[3] = op->bytes ? 0x14 : 0x10;
    desc[8] = 15;
    put_unaligned_le64(x.slot.command_dma, desc+16);
    desc[24] = desc[26] = 128;
    if (op->bytes) {
        desc[28] = desc[31] = 1;
        put_unaligned_le64(bus, prd);
        put_unaligned_le32(op->bytes-1, prd+12);
    }
    return !memcmp(d, desc, 32) && !memcmp(u, cmd, 512) &&
           !memcmp(p, prd, 16) && !memchr_inv(u+512, 0xff, 512);
}

static bool reset_ua(const u8 *r)
{
    u16 len = get_unaligned_be16(r+32);
    const u8 *s = r+34;

    if (r[6] > 1 || r[7] != 2 || len < 8 || len > 18 ||
        get_unaligned_be16(r+10) != len+2 || 8+s[7] > len)
        return false;
    if ((s[0]&0x7f) == 0x70)
        return s[7] >= 6 && (s[2]&15) == 6 && s[12] == 0x29 && !s[13];
    return s[0] == 0x72 && (s[1]&15) == 6 && s[2] == 0x29 && !s[3];
}

static int transfer(enum step step)
{
    const struct op *op = &plan[step];
    u8 *u=x.slot.command, *d=x.slot.list, *r=u+512;
    void __iomem *b=x.base;
    ktime_t end;
    u32 bell;

    if (issued >= 106 || !swap_ready(&x,x.slot.list_dma,1,true))
        return -EBUSY;
    memset(u,0,PAGE_SIZE);
    memset(d,0,PAGE_SIZE);
    memset(r,0xff,512);
    memset(payload,0xa5,PAGE_SIZE);
    d[3]=UTP_CMD_TYPE_UFS_STORAGE << 4;
    d[8]=OCS_INVALID_COMMAND_STATUS;
    put_unaligned_le64(x.slot.command_dma,d+16);
    put_unaligned_le16(512/4,d+24);
    put_unaligned_le16(512/4,d+26);
    if (step==SET_INIT || step==GET_INIT) {
        u[0]=UPIU_TRANSACTION_QUERY_REQ;
        u[5]=step==SET_INIT ? 0x81 : 1;
        u[12]=step==SET_INIT ? 6 : 5;
        u[13]=1;
        if (inject("purge")) u[13]=6;
        if (inject("attr")) u[12]=4;
    }
    if (op->len) {
        u[0]=1;
        memcpy(u+16,op->cdb,op->len);
    }
    if (op->bytes) {
        u[1]=0x40;
        put_unaligned_be32(op->bytes,u+12);
        d[3] |= 4;
        put_unaligned_le16(1,d+28);
        put_unaligned_le16(1024/4,d+30);
        put_unaligned_le64(bus,u+1024);
        put_unaligned_le32(op->bytes-1,u+1036);
    }
    if (step==GPT) {
        if (inject("wrong-lba")) u[21]=2;
        if (inject("wrong-direction")) d[3]=0x12;
        if (inject("wrong-lu")) u[2]=1;
        if (inject("bad-prdt")) u[1036]^=1;
        if (inject("extra-block")) u[24]=2;
    }
    if (step==NOP && inject("query")) u[0]=0x16;
    if (step==GPT && inject("write")) u[16]=0x2a;
    if (!y2q_permit() || !permit(step) || !swap_ready(&x,x.slot.list_dma,1,true))
        return -EPERM;
    end=ktime_add_ms(ktime_get(), step == NOP ? 100 : 500);
    dma_wmb();
    issued++;
    writel(1,b+REG_UTP_TRANSFER_REQ_DOOR_BELL);
    do {
        bell=readl(b+REG_UTP_TRANSFER_REQ_DOOR_BELL);
        if (ktime_compare(ktime_get(),end)>=0 || (step==NOP && inject("timeout")))
            return -ETIMEDOUT;
        if (bell & ~1U) return -EBUSY;
        if (bell) usleep_range(20,40);
    } while (bell);
    dma_rmb();
    if (step!=GET_INIT || get_unaligned_be32(r+20)!=1)
        y2q_ufs_note("step=%d ocs=%x response=%x status=%x\n",step,d[8],r[6],r[7]);

    if (step==TUR && inject("bad-ua") && r[7]==2) r[46]=0x28;
    if (step==TUR && inject("short-sense") && r[7]==2) r[33]=8;
    if (step==TUR && inject("false-good") && !r[7]) r[33]=1;
    if (step==GPT && inject("wrong-tag")) r[3]=1;
    if (step==GPT && inject("residual")) r[15]=1;
    if (!swap_ready(&x,x.slot.list_dma,1,true) || d[8] ||
        r[0]!=(step==NOP ? 0x20 : step<=GET_INIT ? 0x36 : 0x21) || r[1] || r[2] || r[3] || r[8])
        return -EPROTO;
    if (step==NOP)
        return memchr_inv(r+1,0,11) ? -EPROTO : 0;
    if (step==SET_INIT || step==GET_INIT) {
        if (r[6] || r[7] || get_unaligned_be16(r+10) ||
            r[12]!=(step==SET_INIT ? 6 : 5) || r[13]!=1 || r[14] || r[15])
            return -EPROTO;
        if (step==GET_INIT)
            return get_unaligned_be32(r+20) <= 1 ? get_unaligned_be32(r+20) : -EPROTO;
        return 0;
    }
    if (get_unaligned_be32(r+12)) return -EPROTO;
    if (step==TUR && reset_ua(r)) return -EAGAIN;
    if (r[6] || r[7]) return -EIO;
    /* QEMU 10.2.1 sends the empty sense-length word even for GOOD. */
    if (get_unaligned_be16(r+10) &&
        (get_unaligned_be16(r+10)!=2 || get_unaligned_be16(r+32)))
        return -EPROTO;
    return 0;
}

static int sequence(void)
{
    u8 hash[SHA256_DIGEST_SIZE], header[92];
    u32 crc;
    int rc=transfer(NOP);
    if (rc) return rc;
    rc=transfer(SET_INIT);
    if (rc) return rc;
    for (int i=0; i<100; i++) {
        rc=transfer(GET_INIT);
        if (rc<=0) break;
        usleep_range(1000,1500);
    }
    if (rc) return rc<0 ? rc : -ETIMEDOUT;
    rc=transfer(TUR);
    if (rc==-EAGAIN) rc=transfer(TUR);
    if (rc) return rc;
    rc=transfer(CAP);
    if (rc) return rc;
    if (get_unaligned_be64(payload)!=62458879 || get_unaligned_be32(payload+8)!=4096)
        return -ERANGE;
    rc=transfer(GPT);
    if (rc) return rc;
    memcpy(header,payload,92);
    crc=get_unaligned_le32(header+16);
    memset(header+16,0,4);
    if (memcmp(payload,"EFI PART",8) || get_unaligned_le32(payload+12)!=92 ||
        get_unaligned_le64(payload+24)!=1 || get_unaligned_le64(payload+32)!=62458879 ||
        get_unaligned_le64(payload+40)!=6 || get_unaligned_le64(payload+48)!=62458846 ||
        get_unaligned_le64(payload+72)!=2 || get_unaligned_le32(payload+80)!=44 ||
        get_unaligned_le32(payload+84)!=128 || (crc32_le(~0U,header,92)^~0U)!=crc)
        return -EBADMSG;
    sha256(payload,4096,hash);
    return memcmp(hash,expected,sizeof(hash)) ? -ESTALE : 0;
}

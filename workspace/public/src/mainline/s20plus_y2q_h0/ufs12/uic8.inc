// SPDX-License-Identifier: GPL-2.0-only
#include <ufs/unipro.h>
#include <linux/bitfield.h>

#ifdef Y9
static bool y9_second;
static u32 uic_errors;
#endif
#if FIXTURE
#include "model8.inc"
#else
extern int y8_qcom_prepare(struct ufs_hba *);
static u32 y8_reg_read(u32 reg)
{
    return readl(x.base+reg);
}
static void y8_reg_write(u32 val, u32 reg)
{
    writel(val,x.base+reg);
}
#endif

static bool pm_sent;
static int y8_fail(const char *what, s64 got, s64 lo, s64 hi, int rc)
{
    pr_info("U8 refuse check=%s measured=%lld limit=%lld..%lld rc=%d\n",what,got,lo,hi,rc);
    y2q_ufs_note("refuse=%s measured=%lld limit=%lld..%lld rc=%d\n",what,got,lo,hi,rc);
    return rc;
}

static int y8_stage(const char *name)
{
    int rc = y5_stage(name);
    return rc ? y8_fail(name,rc,0,0,rc) : 0;
}

static void y8_errors(const char *where)
{
    void __iomem *b = x.base;
    u32 pa = readl(b+0x38), dl = readl(b+0x3c), net = readl(b+0x40);
    u32 tr = readl(b+0x44), dme = readl(b+0x48);
#ifdef Y9
    uic_errors += !!(readl(b+0x20) & UIC_ERROR);
    y2q_ufs_note("uic=%s ue_snapshots=%u pa/dl/n/t/dme=%x/%x/%x/%x/%x\n",
                 where,uic_errors,pa,dl,net,tr,dme);
#endif
    pr_info("U8 errors=%s is=%x hcs=%x pa/dl/n/t/dme=%x/%x/%x/%x/%x db=%x/%x\n",
        where,readl(b+0x20),readl(b+0x30),pa,dl,net,tr,dme,readl(b+0x58),readl(b+0x78));
}

/* Exclusive, IRQ masked and UTP idle. No retry, even on DME_BUSY. Clear
 * only the indications seen for this command. Never acknowledge a UE. */
static int y8_cmd(u8 op, u16 attr, u32 value, u32 *out)
{
    bool pm = op == UIC_CMD_DME_SET && attr == PA_PWRMODE;
    const u32 want = pm ? UIC_POWER_MODE : UIC_COMMAND_COMPL;
    u32 status, hcs, result, data, allowed = 1 | UIC_COMMAND_COMPL | (pm ? UIC_POWER_MODE : 0);
    ktime_t start, end;
    if (active || !y7_live()) {
        y4_trace(x.base,"uic-guard");
        return y8_fail("uic_idle",active | !y7_live(),0,0,-EBUSY);
    }
    status = y8_reg_read(REG_INTERRUPT_STATUS);
    if (status & ~1U) return y8_fail("stale_is",status,0,1,-EBUSY);
    if (pm) {
        if (pm_sent) return y8_fail("pm_sent",pm_sent,0,0,-EALREADY);
        if (value != 0x11) return y8_fail("pm_target",value,0x11,0x11,-EPERM);
        pm_sent = true;
    }
    start = ktime_get();
    end = ktime_add_ms(start,500);
    y8_reg_write((u32)attr << 16,REG_UIC_COMMAND_ARG_1);
    y8_reg_write(0,REG_UIC_COMMAND_ARG_2);
    y8_reg_write(value,REG_UIC_COMMAND_ARG_3);
    y8_reg_write(op,REG_UIC_COMMAND);
    do {
        status = y8_reg_read(REG_INTERRUPT_STATUS);
        if ((status & want) || (status & ~allowed) ||
            ((status & UIC_COMMAND_COMPL) &&
             (y8_reg_read(REG_UIC_COMMAND_ARG_2) & CONFIG_RESULT_CODE_MASK))) break;
        usleep_range(10,20);
    } while (ktime_before(ktime_get(),end));
    hcs = y8_reg_read(REG_CONTROLLER_STATUS);
    result = y8_reg_read(REG_UIC_COMMAND_ARG_2) & CONFIG_RESULT_CODE_MASK;
    data = y8_reg_read(REG_UIC_COMMAND_ARG_3);
    pr_info("U8 cmd=%x mib=%04x in=%x out=%x is=%x hcs=%x arg2=%x us=%lld\n",
            op,attr,value,data,status,hcs,result,ktime_us_delta(ktime_get(),start));
    if (status & ~allowed) return y8_fail("unexpected_is_bits",status & ~allowed,0,0,-ENOLINK);
    if (result && (status & (want | UIC_COMMAND_COMPL))) {
        /* Only an explicitly unsupported diagnostic counter is optional. */
        if (result != UIC_CMD_RESULT_INVALID_ATTR || op != UIC_CMD_DME_GET ||
            (attr != PA_PACPFRAMECOUNT && attr != PA_PACPERRORCOUNT))
            return y8_fail("uic_result",result,0,0,-EREMOTEIO);
    }
    if (!(status & want)) return y8_fail("uic_completion_bit",status & want,want,want,-ETIMEDOUT);
    if (pm) {
        u32 upmcrs = FIELD_GET(UIC_POWER_MODE_CHANGE_REQ_STATUS_MASK,hcs);
        y2q_ufs_note("pm=11 upmcrs=%u is=%x hcs=%x us=%lld\n",
                    upmcrs,status,hcs,ktime_us_delta(ktime_get(),start));
        if (upmcrs != PWR_LOCAL)
            return y8_fail("upmcrs",upmcrs,PWR_LOCAL,PWR_LOCAL,-ENOLINK);
        /* This is the only expected HCS transition: 0x00f -> 0x10f. */
        if ((hcs ^ x.hcs) & ~UIC_POWER_MODE_CHANGE_REQ_STATUS_MASK)
            return y8_fail("hcs_outside_upmcrs",(hcs ^ x.hcs) &
                ~UIC_POWER_MODE_CHANGE_REQ_STATUS_MASK,0,0,-ENOLINK);
#if !FIXTURE
        x.hcs = hcs;
#endif
    }
    y8_reg_write(status & (UIC_COMMAND_COMPL | UIC_POWER_MODE),REG_INTERRUPT_STATUS);
    status = y8_reg_read(REG_INTERRUPT_STATUS);
    if (status & ~1U) return y8_fail("is_after_ack",status,0,1,-EIO);
    if (!y7_live()) {
        y4_trace(x.base,"uic-end");
        return y8_fail("uic_ownership",0,1,1,-ENOLINK);
    }
    if (out) *out = data;
    return result ? -EOPNOTSUPP : 0;
}

static int y8_counts(const char *where)
{
    u32 frames = 0, errors = 0;
    int f, e;
    y8_errors(where);
    f = y8_cmd(UIC_CMD_DME_GET,PA_PACPFRAMECOUNT,0,&frames);
    if (f && f != -EOPNOTSUPP) return f;
    e = y8_cmd(UIC_CMD_DME_GET,PA_PACPERRORCOUNT,0,&errors);
    if (e && e != -EOPNOTSUPP) return e;
    y2q_ufs_note("pacp=%s frames=%u errors=%u rc=%d/%d\n",where,frames,errors,f,e);
    pr_info("U8 pacp=%s frames=%u errors=%u rc=%d/%d\n",where,frames,errors,f,e);
    return 0;
}

static int y8_clocks(void)
{
    u32 core, cycles, sysclk, cfg;
    int rc;
#if FIXTURE
    if (inject("icc-fail")) return y8_fail("icc",-EIO,0,0,-EIO);
#else
    rc = y8_qcom_prepare(adapter);
    if (rc) return y8_fail("qcom_prepare",rc,0,0,rc);
#endif
    sysclk = y8_reg_read(0xc0);
    cfg = y8_reg_read(0xdc);
    rc = y8_cmd(UIC_CMD_DME_GET,0xd002,0,&core);
    if (rc) return rc;
    rc = y8_cmd(UIC_CMD_DME_GET,0x9007,0,&cycles);
    if (rc) return rc;
    pr_info("U8 ref_cfg1=%x sys1clk=%x core=%x cycles40ns=%x\n",cfg,sysclk,core,cycles);
    if (!(cfg & BIT(26))) return y8_fail("dev_ref_clk",0,1,1,-EIO);
    /* U7c set timers from max_freq at startup. Verify just the timer fields. */
    if (sysclk != 300) return y8_fail("sys1clk",sysclk,300,300,-ERANGE);
    if (((core>>16)&4095) != 300) return y8_fail("cycles_us",(core>>16)&4095,300,300,-ERANGE);
    if (core & BIT(8)) return y8_fail("unipro_div",1,0,0,-ERANGE);
    if ((cycles&127) != 12) return y8_fail("cycles_40ns",cycles&127,12,12,-ERANGE);
    return 0;
}

#define y8_report_pa(name,a) y2q_ufs_note("pa=%s gear=%u/%u lanes=%u/%u series=%u mode=%x term=%u/%u\n", \
    name,(a)->tx,(a)->rx,(a)->active_tx,(a)->active_rx,(a)->series,(a)->power,(a)->term_tx,(a)->term_rx)
#define y8_report_time(g,pg,ta,pta,h,ph,t,s) y2q_ufs_note( \
    "timing gran=%u/%u ta=%u/%u h8=%u/%u peer_target=%u local_h8=%u\n",g,pg,ta,pta,h,ph,t,s)
#include "mode8.inc"

// SPDX-License-Identifier: GPL-2.0-only
/* SM-G986N IYC2. One writer, no user-specified addresses, values or packets.
 * Stock sources, offsets and acceptance conditions in the panel-off report.
 * No display work is called by the guardian. */
#include <linux/of_platform.h>
#include <linux/regmap.h>
#include <linux/pm_runtime.h>
#include <linux/pm_domain.h>

enum pbank { GCC_BANK, CC_BANK, CTL_BANK, INTF_BANK, DSI_BANK, BANKS };
enum {
	TE = 0x288, AR = 0x2b4, FRAME = 0xac, LINE = 0x2b0,
	STATUS = 8, FIFO = 12, MODE = 0x3c, LENGTH = 0x4c,
	TRIGGER = 0x90, INTR = 0x110, TPG = 0x15c, PUSH = 0x17c, CLEAR = 0x1ec
};
#define P_IRQS 0x51115501U
#define P_EMPTY 0x11111000U
#define P_BAD_FIFO 0xcccc4489U

/* IYC2 dtbo, both y2q fragments, all 12 modes. Keep LAST flags, including
 * the consecutive closing/opening generic packets in the second group.
 * dsi_ctrl.c:1093-1134,1522, dsi_ctrl_hw_cmn.c:704-759. */
static const struct {
	u32 size, words[8];
} groups[] = {
	{ 12, { 0x40290003, 0xffa5a59f, 0x80050028, 0 } },
	{ 20, { 0x40290003, 0xff5a5a9f, 0x40290003, 0xffa5a59f, 0x80050010, 0 } },
	{ 8, { 0xc0290003, 0xff5a5a9f } }
};

static DEFINE_MUTEX(panel_lock);
static struct {
	u32 gcc[5], cc[10], active[6], ctl, frame, line, te, ar;
	u32 ver, ctrl, busy, fifo, lane, mode, len, intr, trig, pll, clocks;
	int route;
} ps;
static bool live, spent, sent, dark;
static unsigned int cc_count;
static u32 before_frame, before_line;
static unsigned int kicks, done;
static const char *result = "not-run";
static int battery_start(void);
static bool panel_safe(void);
static bool abandoned;
static u64 job_until;
extern u32 y2q_gcc_entry[5];
extern bool y2q_gcc_sampled;
static bool clocks_held;

static bool job_open(void)
{
	return !READ_ONCE(abandoned) && !READ_ONCE(stopped) && ktime_get_ns() < job_until;
}

#if MODEL
#include "display_model.h"
#else
#if defined(CONFIG_DRM) || defined(CONFIG_SM_DISPCC_8250) || defined(CONFIG_DEVMEM)
#error "Incompatible display owner"
#endif
static struct regmap *gcc_regs;
static struct device_node *gcc_node;
static void __iomem *pb[BANKS];
static const struct { u32 start, len; } banks[BANKS] = {
	[CC_BANK] = { 0xaf00000, 0x10000 }, [CTL_BANK] = { 0xae02000, 0xc00 },
	[INTF_BANK] = { 0xae6b800, 0x2b8 }, [DSI_BANK] = { 0xae94000, 0xb60 }
};

static bool map_panel(void)
{
	static bool tried;
	struct device_node *np;
	struct platform_device *gcc;
	int i;

	if (tried)
		return !!gcc_regs;
	tried = true;
	np = of_find_compatible_node(NULL, NULL, "qcom,gcc-sm8250");
	gcc = np ? of_find_device_by_node(np) : NULL;
	of_node_put(np);
	if (!gcc || !gcc->dev.driver || strcmp(gcc->dev.driver->name, "gcc-sm8250"))
		return false;
	np = of_find_compatible_node(NULL, NULL, "qcom,sm8250-mdss");
	if (!np || of_device_is_available(np)) {
		of_node_put(np);
		return false;
	}
	of_node_put(np);
	/* Keep custody through reboot, even after an incomplete operation. */
	for (i = CC_BANK; i < BANKS; ++i) {
		if (!request_mem_region(banks[i].start, banks[i].len, "y2q-panel"))
			return false;
		pb[i] = ioremap(banks[i].start, banks[i].len);
		if (!pb[i])
			return false;
	}
	gcc_node = gcc->dev.of_node;
	gcc_regs = dev_get_regmap(&gcc->dev, NULL);
	return !!gcc_regs;
}

static u32 hw_read(enum pbank b, unsigned int off)
{
	u32 v;

	if (b == GCC_BANK)
		return regmap_read(gcc_regs, off, &v) ? ~0U : v;
	return readl(pb[b] + off);
}

static void hw_write(enum pbank b, unsigned int off, u32 v)
{
	writel(v, pb[b] + off);
}
#include "supply.h"
#endif

static u32 prd(enum pbank b, unsigned int off)
{
	return job_open() ? hw_read(b, off) : ~0U;
}

static void pwr(enum pbank b, unsigned int off, u32 v)
{
	if (job_open())
		hw_write(b, off, v);
}
#if !MODEL
#include "panel_clock.h"
#endif

static bool panel_health(void)
{
	return completion_done(&services) && fresh() && !READ_ONCE(cooling) &&
	       !smp_load_acquire(&danger) && !READ_ONCE(overheated) && ktime_get_seconds() < 540;
}

static bool panel_safe(void)
{
	return job_open() && panel_health();
}

static const char *panel_gate(void)
{
	static const u32 gcc[] = { 0xb00c, 0xb044, 0xb034, 0xb038, 0xb020 };
	static const u32 cc[] = { 0x3000, 0x2000, 0x605c, 0x2080, 0x200c, 0x2024,
				  0x2028, 0x202c, 0x2004, 0x2038 };
	static const char *const reason[] = { "gdsc", "reset", "disp-xo", "ahb", "mdp", "vsync",
					     "byte", "byte-intf", "pixel", "escape" };
	int i;

	cc_count = 0;
	if (!panel_safe())
		return "health-or-time";
	for (i = 0; i < ARRAY_SIZE(gcc); i++)
		ps.gcc[i] = prd(GCC_BANK, gcc[i]);
	/* Require configuration AHB and inherited MDP/DSI HF. The SF
	 * rotator and QMIP monitor do not witness either transaction. */
	for (i = 0; i < ARRAY_SIZE(gcc); i++)
		if (ps.gcc[i] == ~0U)
			return "gcc-read";
	if ((ps.gcc[0] & 0x80000001) != 1 || (ps.gcc[2] & 0x80000001) != 1)
		return "gcc-clock";
	if (!mmcx_live())
		return "mmcx-unproven";
	if (!clocks_held || (ps.gcc[1] & 0x80000001) != 1)
		return "gcc-xo";
	for (i = 0; i < ARRAY_SIZE(cc); i++) {
		u32 v = ps.cc[i] = prd(CC_BANK, cc[i]);

		cc_count++;
		if (v == ~0U || (i == 0 ? (v & 0x80000007) != BIT(31) :
				 i == 1 ? v & 1 : (v & 0x80000001) != 1))
			return reason[i];
	}
	return NULL;
}

static u32 ds(u32 off)
{
	return prd(DSI_BANK, off);
}

static bool host_error(void)
{
	ps.intr = ds(INTR);
	ps.busy = ds(STATUS);
	ps.fifo = ds(FIFO);
	return (ps.intr & BIT(24)) || (ps.intr & ~(P_IRQS | (P_IRQS << 1))) ||
	       (ps.busy & BIT(31)) || (ps.fifo & P_BAD_FIFO) ||
	       (ds(0x68) & 0x1938000) || (ds(0xb4) & 0x11111) ||
	       (ds(0xc0) & 0x111) || (ds(0x120) & BIT(16));
}

static const char *snapshot_panel(void)
{
	const char *err = panel_gate();
	int i, n = 0;

	if (err)
		return err;
	ps.route = -1;
	for (i = 0; i < 6; ++i) {
		ps.active[i] = prd(CTL_BANK, 0xf4 + 0x200*i);
		if (ps.active[i]) {
			++n;
			ps.route = i;
		}
	}
	if (n != 1 || ps.active[ps.route] != BIT(1))
		return "not-sole-intf1";
	ps.ctl = prd(CTL_BANK, 0x64 + 0x200*ps.route);
	ps.ar = prd(INTF_BANK, AR);
	ps.te = prd(INTF_BANK, TE);
	ps.frame = prd(INTF_BANK, FRAME);
	ps.line = prd(INTF_BANK, LINE);
	ps.ver = ds(0);
	ps.ctrl = ds(4);
	ps.lane = ds(0xa8);
	ps.mode = ds(MODE);
	ps.len = ds(LENGTH);
	ps.clocks = ds(0x11c);
	ps.trig = ds(0x84);
	ps.pll = ds(0xab0);
	if (host_error())
		return "host-error";
	if (ps.ver != 0x20040000 && ps.ver != 0x20040001)
		return "host-version";
	if (ps.frame == ~0U || ps.line == ~0U || ps.te == ~0U || ps.ctl == ~0U ||
	    ps.ctrl == ~0U || ps.lane == ~0U || ps.clocks == ~0U || ps.len > 0xffffff ||
	    ps.pll == ~0U || !(ps.pll & 1) || ds(0x43c) != 1)
		return "invalid-or-pll";
	if ((ps.ar & ~BIT(31)) != 2 && ps.ar != 0)
		return "unexpected-refresh";
	if ((prd(INTF_BANK, 0x26c) & 1) || (ps.clocks & 0x23f) != 0x23f ||
	    (ps.ctrl & 0x1f7) != 0x1f5 || (ps.lane & 0x1f00) != 0x1f00 ||
	    (ds(0x5c) >> 16) != 3200 || (ds(0x330) & 1) || (ds(0x2d8) & 1))
		return "host-mode";
	if ((ps.trig != 0x80000004 && ps.trig != 4) || ds(TPG) || ds(CLEAR) ||
	    (ps.mode != 0x14000000 && ps.mode != 0x10000000) || (ds(0x100) & BIT(28)))
		return "not-sw-trigger";
	if (ps.busy && !(ps.ar & BIT(31) && ps.busy == 5))
		return "busy";
	return NULL;
}

static bool drained(void)
{
	return !(ps.ar & BIT(31)) && (ps.ctl & 1) && !ps.busy &&
	       (!(ps.line & 0xffff) || (ps.line & 0xffff) == 3200) &&
	       (ps.fifo & P_EMPTY) == P_EMPTY && (ps.lane & 0x1f) == 0x1f;
}

static const char *inspect_panel(void)
{
	const char *err;
	u32 te, ar;
	int route;

	memset(&ps, 0, sizeof(ps));
	ps.route = -1;
	cc_count = 0;
	before_frame = before_line = 0;
	if (!map_panel())
		return "owner";
	err = snapshot_panel();
	if (err)
		return err;
	before_frame = ps.frame;
	before_line = ps.line;
	route = ps.route;
	te = ps.te;
	ar = ps.ar;
	msleep(50);
	err = snapshot_panel();
	if (err)
		return err;
	if (ps.route != route || ps.ar != ar || ps.te != te)
		return "route-changed";
	if (ar & BIT(31))
		return (te & BIT(20)) && before_frame != ps.frame ? NULL : "no-refresh-progress";
	return drained() && ps.frame == before_frame && ps.line == before_line ? NULL : "not-idle";
}

static bool set_check(enum pbank b, u32 off, u32 value)
{
	pwr(b, off, value);
	return prd(b, off) == value;
}

static bool clear_fifo(void)
{
	if (!set_check(DSI_BANK, TPG, 0))
		return false;
	pwr(DSI_BANK, CLEAR, 1);
	udelay(1);
	return set_check(DSI_BANK, CLEAR, 0);
}

static const char *transmit(int n, u32 enables, u32 pending)
{
	u64 until;
	u32 arm = enables | BIT(1);
	int i;

	if (!clear_fifo())
		return "fifo-clear";
	/* W1C only DMA_DONE. Require a clean low before every trigger. */
	pwr(DSI_BANK, INTR, enables | 1);
	pwr(DSI_BANK, INTR, arm);
	if (ds(INTR) != (arm | pending) || host_error())
		return "stale-done";
	if (!set_check(DSI_BANK, TPG, 0x30006))
		return "tpg";
	for (i = 0; i < ALIGN(groups[n].size, 8)/4; ++i)
		pwr(DSI_BANK, PUSH, groups[n].words[i]);
	if (!set_check(DSI_BANK, MODE, BIT(28)) || !set_check(DSI_BANK, LENGTH, groups[n].size))
		return "dma-config";
	if (!panel_safe() || host_error() || ps.intr != (arm | pending) || ps.busy ||
	    ds(TPG) != 0x30006)
		return "before-kick";
	wmb();
	until = ktime_get_ns() + 5000000;
	kicks++;
	pwr(DSI_BANK, TRIGGER, 1);
	for (;;) {
		if (host_error() || (ps.intr & ~1U) != (arm | pending))
			return "tx-error";
		if (ktime_get_ns() >= until)
			return "tx-timeout";
		if ((ps.intr & 1) && !ps.busy)
			break;
		udelay(10);
	}
	pwr(DSI_BANK, INTR, arm | 1);
	if (ds(INTR) != (arm | pending) || !clear_fifo())
		return "ack";
	done++;
	return NULL;
}

static const char *panel_off(void)
{
	u32 te = ps.te, ar = ps.ar, mode = ps.mode, len = ps.len;
	int route = ps.route, i;
	u32 frame, line, enables, pending;
	const char *err = inspect_panel();
	u64 until;

	if (err)
		return err;
	if (route != ps.route || ps.te != te || ps.ar != ar || ps.mode != mode || ps.len != len)
		return "read-drift";
	if (ar & BIT(31)) {
		te &= ~BIT(20);
		ar &= ~BIT(31);
		if (!set_check(INTF_BANK, TE, te) || !set_check(INTF_BANK, AR, ar))
			return "drain-readback";
	}
	until = ktime_get_ns() + 200000000;
	do {
		usleep_range(2000, 2100);
		err = snapshot_panel();
		if (err && strcmp(err, "busy"))
			return err;
		if (ps.route != route || ps.ar != ar || ps.te != te)
			return "drain-config";
		if (ktime_get_ns() >= until)
			return "drain-timeout";
	} while (!drained());
	frame = ps.frame;
	line = ps.line;
	enables = ps.intr & (P_IRQS << 1);
	pending = ps.intr & P_IRQS & ~1U;
	for (i = 0; i <= ARRAY_SIZE(groups); i++) {
		if (i == 0 || i == ARRAY_SIZE(groups))
			msleep(i ? 160 : 50);
		err = snapshot_panel();
		if (err)
			return err;
		if (ps.route != route || ps.ar != ar || ps.te != te || !drained() ||
		    ps.frame != frame || ps.line != line ||
		    ps.mode != (i ? BIT(28) : mode) || ps.len != (i ? groups[i-1].size : len) ||
		    (ps.intr & ~(i ? 0U : 1U)) != (pending | enables | (i ? 2 : 0)))
			return "not-stable";
		if (i < ARRAY_SIZE(groups)) {
			err = transmit(i, enables, pending);
			if (err)
				return err;
		}
	}
	if (!set_check(DSI_BANK, MODE, mode) || !set_check(DSI_BANK, LENGTH, len))
		return "restore";
	pwr(DSI_BANK, INTR, enables);
	return ds(INTR) == (enables | pending) && !host_error() ? NULL : "final-error";
}

/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * One reset-free FYG8 g0q DSI0 FIFO shutdown behind the one-shot sequencer.
 *
 * Register map, admission predicates and packet words follow the reviewed
 * design (astra-final sections 1-3): DSI0 offsets are vendor physical offsets
 * from 0x0ae94000, DPU CTL/INTF addresses are absolute. The only writes ever
 * issued target the DSI0 controller registers listed in g0q_off_writable().
 * No MDSS, DPU, INTF, CTL, PHY, PLL or DISPCC register is ever written, the
 * controller soft reset (DSI0+0x118) is never touched, and no clock rate,
 * PLL, trigger selection or autorefresh state is changed.
 *
 * Environment (OF ownership, power/interconnect lease, mapping) and raw
 * register access are supplied by the caller so the same sequencing code runs
 * unchanged against the handset and against a synthetic register model.
 */
#ifndef G0Q_DSI0_PANEL_OFF_H
#define G0Q_DSI0_PANEL_OFF_H
#include <linux/bitmap.h>
#include <linux/bitops.h>
#include <linux/compiler.h>
#include <linux/delay.h>
#include <linux/ioport.h>
#include <linux/ktime.h>
#include <linux/string.h>
#include <linux/sysfs.h>
#include "g0q_oled_handoff.h"

/* Exclusive reservations (sm8450.dtsi 3330-3333, 3365-3369, 3533-3536, 3608-3615). */
#define G0Q_MDSS 0x0ae00000u
#define G0Q_DPU 0x0ae01000u
#define G0Q_DSI0 0x0ae94000u
#define G0Q_PHY 0x0ae94400u
#define G0Q_LANES 0x0ae94600u
#define G0Q_PLL 0x0ae94900u
#define G0Q_DISPCC 0x0af00000u
#define G0Q_DISPCC_SIZE 0x20000u

#define G0Q_CTL_INTF_ACTIVE(n) (0x0ae160f4u + 0x1000u * (n))
#define G0Q_INTF1_FRAME_COUNT 0x0ae360acu
#define G0Q_INTF1_TEAR_LINE 0x0ae362b0u
#define G0Q_INTF1_AUTOREFRESH 0x0ae362b4u
#define G0Q_PHY_CMN_PLL_CNTRL (G0Q_PHY + 0x3cu)
#define G0Q_PLL_STATUS_ONE (G0Q_PLL + 0x1b0u)

/* DSI0 controller, vendor dsi_ctrl_reg.h offsets (mainline 6G XML + 4). */
#define G0Q_D(off) (G0Q_DSI0 + (off))
#define DSI_HW_VERSION G0Q_D(0x000)
#define DSI_CTRL G0Q_D(0x004)
#define DSI_STATUS G0Q_D(0x008)
#define DSI_FIFO_STATUS G0Q_D(0x00c)
#define DSI_DMA_CTRL G0Q_D(0x03c)
#define DSI_DMA_LEN G0Q_D(0x04c)
#define DSI_ACK_ERR G0Q_D(0x068)
#define DSI_TRIG_CTRL G0Q_D(0x084)
#define DSI_SW_TRIGGER G0Q_D(0x090)
#define DSI_LANE_STATUS G0Q_D(0x0a8)
#define DSI_DLN0_PHY_ERR G0Q_D(0x0b4)
#define DSI_TIMEOUT G0Q_D(0x0c0)
#define DSI_DMA_SCHED G0Q_D(0x100)
#define DSI_DMA_SCHED2 G0Q_D(0x104)
#define DSI_ERR_INT_MASK0 G0Q_D(0x10c)
#define DSI_INT_CTRL G0Q_D(0x110)
#define DSI_SOFT_RESET G0Q_D(0x118) /* never accessed */
#define DSI_CLK_STATUS G0Q_D(0x120)
#define DSI_TPG_CTRL G0Q_D(0x15c)
#define DSI_TPG_DMA_INIT G0Q_D(0x17c)
#define DSI_TPG_FIFO_STATUS G0Q_D(0x1dc)
#define DSI_TPG_FIFO_RESET G0Q_D(0x1ec)
#define DSI_VERSION G0Q_D(0x1f4)
#define DSI_CPHY G0Q_D(0x2d8)
#define DSI_SPLIT G0Q_D(0x330)

#define G0Q_DSI_V26 0x20060000u
#define G0Q_TPG_FIFO_MODE 0x00030006u /* BIT(1) | BIT(2) | 3 << 16 */
/* INT_CTRL: even bits are W1C status, the odd bit above each is its enable. */
#define G0Q_INT_STATUS (BIT(0) | BIT(8) | BIT(10) | BIT(12) | BIT(14) | BIT(16) | \
			BIT(20) | BIT(24) | BIT(28) | BIT(30))
#define G0Q_INT_ENABLE (G0Q_INT_STATUS << 1)
#define G0Q_DMA_DONE BIT(0)
#define G0Q_DMA_DONE_EN BIT(1)
#define G0Q_INT_ERROR BIT(24)
#define G0Q_FIFO_ERRORS (BIT(0) | BIT(3) | BIT(7) | BIT(10) | BIT(14) | BIT(18) | BIT(19) | \
			 BIT(22) | BIT(23) | BIT(26) | BIT(27) | BIT(30) | BIT(31))
#define G0Q_LANE_FIFOS_EMPTY (BIT(12) | BIT(16) | BIT(20) | BIT(24) | BIT(28))
#define G0Q_ACK_ERRORS (BIT(15) | BIT(16) | BIT(17) | BIT(20) | BIT(23) | BIT(24))
#define G0Q_DLN0_ERRORS (BIT(0) | BIT(4) | BIT(8) | BIT(12) | BIT(16))
#define G0Q_TIMEOUT_ERRORS (BIT(0) | BIT(4) | BIT(8))
#define G0Q_PLL_UNLOCKED BIT(16)
/* TRIG_CTRL fields known to this sender: DMA[2:0], MDP[6:4], STREAM[9:8], BLOCK[12], TE[31]. */
#define G0Q_TRIG_KNOWN (GENMASK(2, 0) | GENMASK(6, 4) | GENMASK(9, 8) | BIT(12) | BIT(31))
#define G0Q_TRIG_SW 4u
#define G0Q_DONE_BUDGET_US 5000 /* vendor dsi_ctrl_hw_cmn_poll_dma_status() */
#define G0Q_POLL_US 10

/* DISPCC (dispcc-sm8450.c 829-1664): GDSCR and branch CBCRs required for access. */
#define G0Q_CC_GDSC 0x9000u
#define G0Q_CC_AHB 0x80a4u
#define G0Q_CC_MDP 0x800cu
#define G0Q_CC_BYTE0 0x8028u
#define G0Q_CC_BYTE0_INTF 0x802cu
#define G0Q_CC_PCLK0 0x8004u
#define G0Q_CC_ESC0 0x8038u
#define G0Q_GDSC_PWR_ON BIT(31)
#define G0Q_CBCR_OFF BIT(31)
#define G0Q_CBCR_EN BIT(0)

enum g0q_word {
	/* DISPCC: required gate words, then record-only branch/RCG words. */
	W_GDSC, W_AHB, W_MDP, W_BYTE0, W_BYTE0_INTF, W_PCLK0, W_ESC0,
	W_MDP_LUT, W_VSYNC, W_MDP_RCG_CMD, W_MDP_RCG_CFG, W_BYTE0_RCG_CMD,
	W_BYTE0_RCG_CFG, W_PCLK0_RCG_CMD, W_PCLK0_RCG_CFG,
	/* DPU */
	W_CTL0, W_CTL1, W_CTL2, W_CTL3, W_CTL4, W_CTL5, W_AUTOREFRESH, W_FRAME, W_TEAR,
	/* DSI0 */
	W_HW_VERSION, W_CTRL, W_STATUS, W_FIFO, W_DMA_CTRL, W_DMA_LEN, W_ACK, W_TRIG,
	W_LANE, W_DLN0, W_TIMEOUT, W_SCHED, W_SCHED2, W_ERRMASK, W_INT, W_CLK, W_TPG,
	W_TPG_FIFO, W_CPHY, W_SPLIT, W_VERSION,
	/* PHY/PLL */
	W_PLL_CNTRL, W_PLL_STATUS,
	/* Per packet: last INT_CTRL, FIFO_STATUS, elapsed microseconds. */
	W_PKT, W_FINAL_STATUS = W_PKT + 12, W_FINAL_FIFO, W_FINAL_INT,
	/* Last error-bank sample taken during an admitted transaction. */
	W_E_ACK, W_E_DLN0, W_E_TIMEOUT, W_E_CLK,
	W_ICC_RC, W_FLAGS, G0Q_WORDS
};

enum g0q_outcome {
	G0Q_PENDING, G0Q_DONE,
	G0Q_SKIP_NODE, G0Q_SKIP_DRIVER_BOUND, G0Q_SKIP_REGION, G0Q_SKIP_POWER,
	G0Q_SKIP_ICC, G0Q_SKIP_GCC, G0Q_SKIP_IRQ, G0Q_SKIP_MAP, G0Q_SKIP_CLOCK,
	G0Q_SKIP_VERSION, G0Q_SKIP_ROUTE, G0Q_SKIP_AUTOREFRESH, G0Q_SKIP_READ,
	G0Q_SKIP_MODE, G0Q_SKIP_BUSY, G0Q_SKIP_ULPS, G0Q_SKIP_PLL, G0Q_SKIP_FIFO,
	G0Q_SKIP_ERROR, G0Q_SKIP_TRIGGER, G0Q_SKIP_PENDING_IRQ, G0Q_SKIP_LINK,
	G0Q_ABORT_CLOCK, G0Q_ABORT_STATE, G0Q_ABORT_ERROR, G0Q_ABORT_TIMEOUT,
	G0Q_ABORT_ACK, G0Q_ABORT_FINAL, G0Q_FAIL_WHITELIST, G0Q_OUTCOMES
};

static const char *const g0q_outcome_name[G0Q_OUTCOMES] = {
	"PENDING", "DONE",
	"SKIP_NODE", "SKIP_DRIVER_BOUND", "SKIP_REGION", "SKIP_POWER",
	"SKIP_ICC", "SKIP_GCC", "SKIP_IRQ", "SKIP_MAP", "SKIP_CLOCK",
	"SKIP_VERSION", "SKIP_ROUTE", "SKIP_AUTOREFRESH", "SKIP_READ",
	"SKIP_MODE", "SKIP_BUSY", "SKIP_ULPS", "SKIP_PLL", "SKIP_FIFO",
	"SKIP_ERROR", "SKIP_TRIGGER", "SKIP_PENDING_IRQ", "SKIP_LINK",
	"ABORT_CLOCK", "ABORT_STATE", "ABORT_ERROR", "ABORT_TIMEOUT",
	"ABORT_ACK", "ABORT_FINAL", "FAIL_WHITELIST",
};

enum g0q_stage {
	G0Q_ST_LOADED = 1, G0Q_ST_OVERLAY, G0Q_ST_PROBE, G0Q_ST_OWNERS, G0Q_ST_REGIONS,
	G0Q_ST_LEASE, G0Q_ST_MAPPED, G0Q_ST_GATED, G0Q_ST_ADMITTED, G0Q_ST_SENDING,
	G0Q_ST_SENT, G0Q_ST_RESTORED,
};

/* FLAGS word. */
#define G0Q_F_ANY_WRITE BIT(0)
#define G0Q_F_REGIONS_HELD BIT(1)
#define G0Q_F_REGIONS_RELEASED BIT(2)
#define G0Q_F_RESTORED BIT(3)
#define G0Q_F_LEASE_KEPT BIT(4)
#define G0Q_F_MMIO_STOPPED BIT(5)
#define G0Q_F_TRIGGERED(n) BIT(8 + (n))
#define G0Q_F_FIFO_CLEANED(n) BIT(12 + (n))

struct g0q_off_ctx;

struct g0q_off_io {
	u32 (*rd)(struct g0q_off_ctx *ctx, u32 pa);
	void (*wr)(struct g0q_off_ctx *ctx, u32 pa, u32 val);
};

/* Each returns 0 or a g0q_outcome and must perform no downstream MMIO. */
struct g0q_off_env {
	int (*owners)(struct g0q_off_ctx *ctx);	/* OF identity, no bound driver */
	int (*lease)(struct g0q_off_ctx *ctx);	/* MMCX, cpu-cfg, GCC, IRQ; kept for boot */
	int (*map)(struct g0q_off_ctx *ctx);	/* map only the used windows */
	void (*finish)(struct g0q_off_ctx *ctx); /* drop locks/maps; never power down */
};

struct g0q_off_ctx {
	const struct g0q_off_io *io;
	const struct g0q_off_env *env;
	void *priv;
	struct resource *held[6];
	struct g0q_panel_attempt attempt;
	struct mipi_dsi_host host;
	struct mipi_dsi_device dsi;
	struct mipi_dsi_host_ops host_ops;
	int outcome, rc;
	unsigned int stage, sent, hw_done;
	u32 saved_dma_ctrl, saved_dma_len, saved_int_en;
	u32 words[G0Q_WORDS];
	DECLARE_BITMAP(valid, G0Q_WORDS);
	bool stopped;
};

static const struct { u32 start, size; } g0q_regions[6] = {
	{ G0Q_MDSS, 0x1000 }, { G0Q_DPU, 0x8f000 }, { G0Q_DSI0, 0x400 },
	{ G0Q_PHY, 0x200 }, { G0Q_LANES, 0x280 }, { G0Q_PLL, 0x260 },
};

/* The packet table. Every DMA write is checked against it before any MMIO. */
static const struct {
	u32 w0, w1, len;
} g0q_packets[4] = {
	{ 0xc0290003, 0xffa5a59f, 8 },	/* generic long 9f a5 a5 */
	{ 0x80050028, 0x00000000, 4 },	/* DCS display off, 20 ms */
	{ 0x80050010, 0x00000000, 4 },	/* DCS sleep in */
	{ 0xc0290003, 0xff5a5a9f, 8 },	/* generic long 9f 5a 5a, 120 ms */
};

static void g0q_set(struct g0q_off_ctx *ctx, unsigned int w, u32 v)
{
	ctx->words[w] = v;
	__set_bit(w, ctx->valid);
}

static u32 g0q_rd(struct g0q_off_ctx *ctx, u32 pa, int w)
{
	u32 v = ctx->io->rd(ctx, pa);

	if (w >= 0)
		g0q_set(ctx, w, v);
	return v;
}

static bool g0q_off_writable(u32 pa)
{
	switch (pa) {
	case DSI_INT_CTRL: case DSI_TPG_CTRL: case DSI_TPG_DMA_INIT: case DSI_DMA_CTRL:
	case DSI_DMA_LEN: case DSI_SW_TRIGGER: case DSI_TPG_FIFO_RESET:
		return true;
	}
	return false;
}

static void g0q_wr(struct g0q_off_ctx *ctx, u32 pa, u32 v)
{
	if (WARN_ON(!g0q_off_writable(pa) || ctx->stopped))
		return;
	ctx->words[W_FLAGS] |= G0Q_F_ANY_WRITE;
	ctx->io->wr(ctx, pa, v);
}

static int g0q_end(struct g0q_off_ctx *ctx, int outcome, int rc)
{
	if (ctx->outcome == G0Q_PENDING) {
		ctx->outcome = outcome;
		ctx->rc = rc;
	}
	return rc;
}

static void g0q_release_regions(struct g0q_off_ctx *ctx)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(ctx->held); i++) {
		if (ctx->held[i])
			release_mem_region(g0q_regions[i].start, g0q_regions[i].size);
		ctx->held[i] = NULL;
	}
	ctx->words[W_FLAGS] &= ~G0Q_F_REGIONS_HELD;
	ctx->words[W_FLAGS] |= G0Q_F_REGIONS_RELEASED;
}

static int g0q_claim_regions(struct g0q_off_ctx *ctx)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(g0q_regions); i++) {
		ctx->held[i] = request_mem_region_exclusive(g0q_regions[i].start,
							    g0q_regions[i].size,
							    "g0q-dsi0-panel-off");
		if (!ctx->held[i]) {
			g0q_release_regions(ctx);
			return -EBUSY;
		}
	}
	ctx->words[W_FLAGS] |= G0Q_F_REGIONS_HELD;
	return 0;
}

static bool g0q_branch_on(u32 v)
{
	return (v & G0Q_CBCR_EN) && !(v & G0Q_CBCR_OFF);
}

/* Safe-access gate. Reads only DISPCC. Any failure stops all further MMIO. */
static int g0q_gate(struct g0q_off_ctx *ctx, bool record)
{
	static const u32 req[] = { G0Q_CC_AHB, G0Q_CC_MDP, G0Q_CC_BYTE0,
				   G0Q_CC_BYTE0_INTF, G0Q_CC_PCLK0, G0Q_CC_ESC0 };
	static const u32 rec[] = { 0x801c, 0x8024, 0x80ec, 0x80f0, 0x8134, 0x8138,
				   0x80bc, 0x80c0 };
	unsigned int i;
	u32 v;

	v = g0q_rd(ctx, G0Q_DISPCC + G0Q_CC_GDSC, record ? W_GDSC : -1);
	if (!(v & G0Q_GDSC_PWR_ON))
		goto off;
	for (i = 0; i < ARRAY_SIZE(req); i++) {
		v = g0q_rd(ctx, G0Q_DISPCC + req[i], record ? W_AHB + i : -1);
		if (!g0q_branch_on(v))
			goto off;
	}
	if (record)
		for (i = 0; i < ARRAY_SIZE(rec); i++)
			g0q_rd(ctx, G0Q_DISPCC + rec[i], W_MDP_LUT + i);
	return 0;
off:
	ctx->stopped = true;
	ctx->words[W_FLAGS] |= G0Q_F_MMIO_STOPPED;
	return -EIO;
}

static int g0q_route(const u32 *ctl)
{
	unsigned int i, routes = 0;

	for (i = 0; i < 6; i++) {
		if (!ctl[i])
			continue;
		if (ctl[i] != BIT(1))
			return -EBUSY;
		routes++;
	}
	return routes == 1 ? 0 : -EBUSY;
}

/* Errors observed in a raw sample, independent of the aggregate ERROR bit. */
static bool g0q_errors(u32 intr, u32 fifo, u32 status, u32 ack, u32 dln0, u32 tmo, u32 clk)
{
	return (intr & G0Q_INT_ERROR) || (fifo & G0Q_FIFO_ERRORS) || (status & BIT(31)) ||
	       (ack & G0Q_ACK_ERRORS) || (dln0 & G0Q_DLN0_ERRORS) ||
	       (tmo & G0Q_TIMEOUT_ERRORS) || (clk & G0Q_PLL_UNLOCKED);
}

static int g0q_sample_errors(struct g0q_off_ctx *ctx, u32 intr, u32 fifo, u32 status)
{
	u32 ack = g0q_rd(ctx, DSI_ACK_ERR, W_E_ACK);
	u32 dln0 = g0q_rd(ctx, DSI_DLN0_PHY_ERR, W_E_DLN0);
	u32 tmo = g0q_rd(ctx, DSI_TIMEOUT, W_E_TIMEOUT);
	u32 clk = g0q_rd(ctx, DSI_CLK_STATUS, W_E_CLK);

	return g0q_errors(intr, fifo, status, ack, dln0, tmo, clk) ? -EIO : 0;
}

/* claim_existing(): gate, read, admit. No DSI write happens here. */
static int g0q_claim(void *opaque, struct mipi_dsi_device **dsi, struct g0q_dsi0_state *state)
{
	static const struct { u32 pa; int w; } dsi_reads[] = {
		{ DSI_CTRL, W_CTRL }, { DSI_STATUS, W_STATUS }, { DSI_FIFO_STATUS, W_FIFO },
		{ DSI_DMA_CTRL, W_DMA_CTRL }, { DSI_DMA_LEN, W_DMA_LEN }, { DSI_ACK_ERR, W_ACK },
		{ DSI_TRIG_CTRL, W_TRIG }, { DSI_LANE_STATUS, W_LANE },
		{ DSI_DLN0_PHY_ERR, W_DLN0 }, { DSI_TIMEOUT, W_TIMEOUT },
		{ DSI_DMA_SCHED, W_SCHED }, { DSI_DMA_SCHED2, W_SCHED2 },
		{ DSI_ERR_INT_MASK0, W_ERRMASK }, { DSI_INT_CTRL, W_INT },
		{ DSI_CLK_STATUS, W_CLK }, { DSI_TPG_CTRL, W_TPG },
		{ DSI_TPG_FIFO_STATUS, W_TPG_FIFO }, { DSI_CPHY, W_CPHY },
		{ DSI_SPLIT, W_SPLIT }, { DSI_VERSION, W_VERSION },
		{ G0Q_PHY_CMN_PLL_CNTRL, W_PLL_CNTRL }, { G0Q_PLL_STATUS_ONE, W_PLL_STATUS },
	};
	struct g0q_off_ctx *ctx = opaque;
	const u32 *w = ctx->words;
	unsigned int i;
	int skip;
	u32 trig;

	if (g0q_gate(ctx, true)) {
		skip = G0Q_SKIP_CLOCK;
		goto reject;
	}
	ctx->stage = G0Q_ST_GATED;
	if (g0q_rd(ctx, DSI_HW_VERSION, W_HW_VERSION) != G0Q_DSI_V26) {
		skip = G0Q_SKIP_VERSION;
		goto reject;
	}
	for (i = 0; i < 6; i++)
		state->ctl_intf_active[i] = g0q_rd(ctx, G0Q_CTL_INTF_ACTIVE(i), W_CTL0 + i);
	state->intf1_autorefresh = g0q_rd(ctx, G0Q_INTF1_AUTOREFRESH, W_AUTOREFRESH);
	g0q_rd(ctx, G0Q_INTF1_FRAME_COUNT, W_FRAME);
	g0q_rd(ctx, G0Q_INTF1_TEAR_LINE, W_TEAR);
	if (g0q_route(state->ctl_intf_active)) {
		skip = G0Q_SKIP_ROUTE;
		goto reject;
	}
	if (state->intf1_autorefresh & BIT(31)) {
		skip = G0Q_SKIP_AUTOREFRESH;
		goto reject;
	}
	for (i = 0; i < ARRAY_SIZE(dsi_reads); i++)
		g0q_rd(ctx, dsi_reads[i].pa, dsi_reads[i].w);
	state->dsi_ctrl = w[W_CTRL];
	state->dsi_status = w[W_STATUS];
	state->lane_status = w[W_LANE];
	trig = w[W_TRIG];

	for (i = W_CTL0; i <= W_PLL_STATUS; i++)
		if (w[i] == ~0U) {
			skip = G0Q_SKIP_READ;
			goto reject;
		}
	if ((w[W_CTRL] & 0x1f7) != 0x1f5)
		skip = G0Q_SKIP_MODE;
	else if (w[W_STATUS] & GENMASK(4, 0))
		skip = G0Q_SKIP_BUSY;
	else if ((w[W_LANE] & GENMASK(12, 8)) != GENMASK(12, 8))
		skip = G0Q_SKIP_ULPS;
	else if (!(w[W_PLL_CNTRL] & BIT(0)) || !(w[W_PLL_STATUS] & BIT(0)))
		skip = G0Q_SKIP_PLL;
	else if (g0q_errors(w[W_INT], w[W_FIFO], w[W_STATUS], w[W_ACK], w[W_DLN0],
			    w[W_TIMEOUT], w[W_CLK]))
		skip = G0Q_SKIP_ERROR;
	else if ((w[W_FIFO] & G0Q_LANE_FIFOS_EMPTY) != G0Q_LANE_FIFOS_EMPTY || w[W_TPG])
		skip = G0Q_SKIP_FIFO;
	else if ((trig & ~G0Q_TRIG_KNOWN) || (trig & GENMASK(2, 0)) != G0Q_TRIG_SW ||
		 (trig & (GENMASK(6, 4) | GENMASK(9, 8) | BIT(12))) ||
		 (w[W_SCHED] & BIT(28)) || (w[W_SPLIT] & BIT(0)) || (w[W_CPHY] & BIT(0)) ||
		 (w[W_DMA_CTRL] & BIT(31)))
		skip = G0Q_SKIP_TRIGGER;
	else if (w[W_INT] & G0Q_INT_STATUS)
		skip = G0Q_SKIP_PENDING_IRQ;
	else
		skip = 0;
	if (skip)
		goto reject;

	ctx->saved_dma_ctrl = w[W_DMA_CTRL];
	ctx->saved_dma_len = w[W_DMA_LEN];
	ctx->saved_int_en = w[W_INT] & G0Q_INT_ENABLE;
	ctx->stage = G0Q_ST_ADMITTED;
	*dsi = &ctx->dsi;
	return 0;
reject:
	/* No write has happened: drop the address custody, keep the power lease. */
	g0q_release_regions(ctx);
	return g0q_end(ctx, skip, -EBUSY);
}

/* Recheck before each packet. Reads only; any change stops the attempt. */
static int g0q_recheck(struct g0q_off_ctx *ctx, unsigned int n)
{
	u32 ctl[6], intr, fifo, status, lane;
	unsigned int i;

	if (g0q_gate(ctx, false))
		return g0q_end(ctx, G0Q_ABORT_CLOCK, -EIO);
	for (i = 0; i < 6; i++)
		ctl[i] = g0q_rd(ctx, G0Q_CTL_INTF_ACTIVE(i), -1);
	if (g0q_route(ctl) || memcmp(ctl, &ctx->words[W_CTL0], sizeof(ctl)) ||
	    (g0q_rd(ctx, G0Q_INTF1_AUTOREFRESH, -1) & BIT(31)))
		return g0q_end(ctx, G0Q_ABORT_STATE, -EBUSY);
	status = g0q_rd(ctx, DSI_STATUS, -1);
	fifo = g0q_rd(ctx, DSI_FIFO_STATUS, W_PKT + 3 * n + 1);
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_PKT + 3 * n);
	lane = g0q_rd(ctx, DSI_LANE_STATUS, -1);
	if (g0q_sample_errors(ctx, intr, fifo, status))
		return g0q_end(ctx, G0Q_ABORT_ERROR, -EIO);
	if ((status & GENMASK(4, 0)) || (lane & GENMASK(12, 8)) != GENMASK(12, 8) ||
	    (fifo & G0Q_LANE_FIFOS_EMPTY) != G0Q_LANE_FIFOS_EMPTY ||
	    (intr & G0Q_INT_STATUS) ||
	    (intr & G0Q_INT_ENABLE & ~G0Q_DMA_DONE_EN) != (ctx->saved_int_en & ~G0Q_DMA_DONE_EN))
		return g0q_end(ctx, G0Q_ABORT_STATE, -EBUSY);
	return 0;
}

static ssize_t g0q_transfer(struct mipi_dsi_host *host, const struct mipi_dsi_msg *msg)
{
	struct g0q_off_ctx *ctx = container_of(host, struct g0q_off_ctx, host);
	unsigned int n = ctx->sent, i;
	const u8 *b = msg->tx_buf;
	u32 w0, w1, intr, fifo, status, armed;
	ktime_t start, deadline;

	/* Encode exactly as the FYG8 FIFO path, then require the table entry. */
	if (n >= ARRAY_SIZE(g0q_packets) || msg->channel || msg->flags || msg->rx_len || !b)
		return g0q_end(ctx, G0Q_FAIL_WHITELIST, -EINVAL);
	if (msg->type == MIPI_DSI_GENERIC_LONG_WRITE && msg->tx_len == 3) {
		w0 = BIT(31) | BIT(30) | (u32)msg->type << 16 | msg->tx_len;
		w1 = 0xff000000u | (u32)b[2] << 16 | (u32)b[1] << 8 | b[0];
	} else if (msg->type == MIPI_DSI_DCS_SHORT_WRITE && msg->tx_len == 2) {
		w0 = BIT(31) | (u32)msg->type << 16 | (u32)b[1] << 8 | b[0];
		w1 = 0; /* extra zero DWORD for an odd DWORD count */
	} else {
		return g0q_end(ctx, G0Q_FAIL_WHITELIST, -EINVAL);
	}
	if (w0 != g0q_packets[n].w0 || w1 != g0q_packets[n].w1)
		return g0q_end(ctx, G0Q_FAIL_WHITELIST, -EINVAL);
	ctx->sent++;
	ctx->stage = G0Q_ST_SENDING;
	if (g0q_recheck(ctx, n))
		return ctx->rc;

	/* Arm raw DONE with known enables only; zero writes no W1C status. */
	armed = ctx->saved_int_en | G0Q_DMA_DONE_EN;
	g0q_wr(ctx, DSI_INT_CTRL, armed);
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_PKT + 3 * n);
	if ((intr & G0Q_INT_ENABLE) != armed || (intr & G0Q_INT_STATUS))
		return g0q_end(ctx, G0Q_ABORT_STATE, -EBUSY);

	/* dsi_ctrl_hw_cmn_kickoff_fifo_command() order. */
	g0q_wr(ctx, DSI_TPG_CTRL, G0Q_TPG_FIFO_MODE);
	g0q_wr(ctx, DSI_TPG_DMA_INIT, w0);
	g0q_wr(ctx, DSI_TPG_DMA_INIT, w1);
	g0q_wr(ctx, DSI_DMA_CTRL, (ctx->saved_dma_ctrl & ~(BIT(31) | BIT(30) | BIT(26))) | BIT(28));
	g0q_wr(ctx, DSI_DMA_LEN, g0q_packets[n].len);
	wmb();
	ctx->words[W_FLAGS] |= G0Q_F_TRIGGERED(n);
	g0q_wr(ctx, DSI_SW_TRIGGER, 1);
	/* dsi_ctrl_hw_cmn_reset_cmd_fifo(): TPG-FIFO-local, not the controller reset. */
	g0q_wr(ctx, DSI_TPG_CTRL, 0);
	g0q_wr(ctx, DSI_TPG_FIFO_RESET, 1);
	udelay(1);
	g0q_wr(ctx, DSI_TPG_FIFO_RESET, 0);
	ctx->words[W_FLAGS] |= G0Q_F_FIFO_CLEANED(n);

	start = ktime_get();
	deadline = ktime_add_us(start, G0Q_DONE_BUDGET_US);
	for (i = 0;; i++) {
		bool late = ktime_after(ktime_get(), deadline);

		intr = g0q_rd(ctx, DSI_INT_CTRL, W_PKT + 3 * n);
		fifo = g0q_rd(ctx, DSI_FIFO_STATUS, W_PKT + 3 * n + 1);
		status = g0q_rd(ctx, DSI_STATUS, -1);
		g0q_set(ctx, W_PKT + 3 * n + 2, (u32)ktime_us_delta(ktime_get(), start));
		/* Errors win over DONE, including an error concurrent with DONE. */
		if (g0q_sample_errors(ctx, intr, fifo, status))
			return g0q_end(ctx, G0Q_ABORT_ERROR, -EIO);
		if ((intr & G0Q_DMA_DONE) && !(status & GENMASK(4, 0)))
			break;
		if (late)
			return g0q_end(ctx, G0Q_ABORT_TIMEOUT, -ETIMEDOUT);
		udelay(G0Q_POLL_US);
	}
	/* Acknowledge only our DONE and verify it cleared. */
	g0q_wr(ctx, DSI_INT_CTRL, armed | G0Q_DMA_DONE);
	intr = g0q_rd(ctx, DSI_INT_CTRL, -1);
	if (intr & G0Q_INT_STATUS)
		return g0q_end(ctx, G0Q_ABORT_ACK, -EIO);
	ctx->hw_done++;
	return g0q_packets[n].len;
}

/* Restore ordinary fields only after four clean packets and the final wait. */
static void g0q_release(void *opaque)
{
	struct g0q_off_ctx *ctx = opaque;
	u32 status, fifo, intr;

	if (ctx->stopped || ctx->outcome != G0Q_PENDING || ctx->hw_done != 4) {
		/* Partial transaction: no relock, no restore, keep address custody. */
		if (!(ctx->words[W_FLAGS] & G0Q_F_ANY_WRITE))
			g0q_release_regions(ctx);
		return;
	}
	ctx->stage = G0Q_ST_SENT;
	if (g0q_gate(ctx, false)) {
		g0q_end(ctx, G0Q_ABORT_FINAL, -EIO);
		return;
	}
	status = g0q_rd(ctx, DSI_STATUS, W_FINAL_STATUS);
	fifo = g0q_rd(ctx, DSI_FIFO_STATUS, W_FINAL_FIFO);
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_FINAL_INT);
	if (g0q_sample_errors(ctx, intr, fifo, status) || (status & GENMASK(4, 0)) ||
	    (intr & G0Q_INT_STATUS)) {
		g0q_end(ctx, G0Q_ABORT_FINAL, -EIO);
		return;
	}
	g0q_wr(ctx, DSI_DMA_CTRL, ctx->saved_dma_ctrl);
	g0q_wr(ctx, DSI_DMA_LEN, ctx->saved_dma_len);
	g0q_wr(ctx, DSI_INT_CTRL, ctx->saved_int_en);
	ctx->words[W_FLAGS] |= G0Q_F_RESTORED;
	g0q_release_regions(ctx);
	ctx->stage = G0Q_ST_RESTORED;
	g0q_end(ctx, G0Q_DONE, 0);
}

/* The single boot-lifetime attempt. Returns the outcome; details stay in ctx. */
static int g0q_off_run(struct g0q_off_ctx *ctx)
{
	const struct g0q_panel_link link = { g0q_claim, g0q_release, ctx };
	int o, ret;

	g0q_set(ctx, W_FLAGS, 0);
	ctx->stage = G0Q_ST_OWNERS;
	o = ctx->env->owners(ctx);
	if (o) {
		g0q_end(ctx, o, ctx->rc ? ctx->rc : -ENODEV);
		goto out;
	}
	ctx->stage = G0Q_ST_REGIONS;
	if (g0q_claim_regions(ctx)) {
		g0q_end(ctx, G0Q_SKIP_REGION, -EBUSY);
		goto out;
	}
	ctx->stage = G0Q_ST_LEASE;
	o = ctx->env->lease(ctx);
	if (o) {
		g0q_release_regions(ctx);
		g0q_end(ctx, o, ctx->rc ? ctx->rc : -ENODEV);
		goto out;
	}
	ctx->stage = G0Q_ST_MAPPED;
	o = ctx->env->map(ctx);
	if (o) {
		g0q_release_regions(ctx);
		g0q_end(ctx, o, ctx->rc ? ctx->rc : -ENOMEM);
		goto out;
	}
	ctx->host_ops.transfer = g0q_transfer;
	ctx->host.ops = &ctx->host_ops;
	ctx->dsi.host = &ctx->host;
	ctx->dsi.attached = true;
	ctx->dsi.channel = 0;
	ctx->dsi.lanes = 4;
	ctx->dsi.mode_flags = 0;
	ret = g0q_oled_off_once(&ctx->attempt, &link);
	if (ret && ctx->outcome == G0Q_PENDING) {
		/* The sequencer's own predicate or link check refused before TX. */
		if (!(ctx->words[W_FLAGS] & G0Q_F_ANY_WRITE))
			g0q_release_regions(ctx);
		g0q_end(ctx, G0Q_SKIP_LINK, ret);
	}
out:
	ctx->env->finish(ctx);
	return ctx->outcome;
}

/* One fixed-width line: outcome, stage, rc, started, completed, raw words. */
static int g0q_off_format(const struct g0q_off_ctx *ctx, char *buf)
{
	int n, i;

	n = sysfs_emit(buf, "PANELOFF1 %s %u %d %u %u",
		       g0q_outcome_name[ctx->outcome < G0Q_OUTCOMES ? ctx->outcome : 0],
		       ctx->stage, ctx->rc, ctx->attempt.packets_started,
		       ctx->attempt.packets_completed);
	for (i = 0; i < G0Q_WORDS; i++)
		n += test_bit(i, ctx->valid) ?
			sysfs_emit_at(buf, n, " %08x", ctx->words[i]) :
			sysfs_emit_at(buf, n, " xxxxxxxx");
	return n + sysfs_emit_at(buf, n, "\n");
}
#endif

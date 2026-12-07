/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * One reset-free FYG8 g0q DSI0 FIFO shutdown behind the one-shot sequencer,
 * preceded (r3) by the FYG8 vendor sequence-1 drain of an inherited INTF1
 * autorefresh (sde_encoder_phys_cmd.c 1849-1885): disconnect external TE,
 * clear the autorefresh enable, wait out the in-flight frame.
 *
 * Register map, admission predicates and packet words follow the reviewed
 * designs (astra-final sections 1-3, astra-drain-final A-E): DSI0 offsets are
 * vendor physical offsets from 0x0ae94000, DPU CTL/INTF addresses are absolute.
 * The only writes ever issued are listed in g0q_off_writable(): the DSI0 FIFO
 * sender registers, and at most once each the two INTF1 words
 * TEAR_SYNC_CONFIG_VSYNC and TEAR_AUTOREFRESH_CONFIG with exactly one bit
 * (20, resp. 31) cleared from the word read immediately before. No MDSS, CTL,
 * other INTF, PHY, PLL or DISPCC register is ever written, the controller soft
 * reset (DSI0+0x118) is never touched, no clock rate, PLL or trigger selection
 * is changed, and the two INTF1 words are never restored or re-enabled.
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

/*
 * Exclusive reservations (sm8450.dtsi 3330-3333, 3365-3369, 3533-3536,
 * 3608-3615). DPU "vbif" is the second reg of the live DPU node (candidate
 * DTB 2c9f4152: 0x0aeb0000/0x3000). The vendor-only "regdma" range
 * (g0q_kor_singlex_w00_r12.dts 3315) is not described by the live DT, so no
 * driver can claim it; it is neither reserved nor accessed.
 */
#define G0Q_MDSS 0x0ae00000u
#define G0Q_DPU 0x0ae01000u
#define G0Q_VBIF 0x0aeb0000u
#define G0Q_DSI0 0x0ae94000u
#define G0Q_PHY 0x0ae94400u
#define G0Q_LANES 0x0ae94600u
#define G0Q_PLL 0x0ae94900u
#define G0Q_DISPCC 0x0af00000u
#define G0Q_DISPCC_SIZE 0x20000u

/* DPU CTL/INTF (mainline dpu_hw_ctl.c 35, vendor sde_hw_ctl.c 27; dpu_hw_intf.c 49-93). */
#define G0Q_CTL(n) (0x0ae16000u + 0x1000u * (n))
#define G0Q_CTL_INTF_ACTIVE(n) (G0Q_CTL(n) + 0x0f4u)
/*
 * CTL_STATUS BIT(0) set = scheduler idle (frame done), clear = busy. FYG8
 * _sde_encoder_phys_cmd_is_scheduler_idle() (sde_encoder_phys_cmd.c 767-808,
 * the test at 784-792) treats BIT(0) set with a pending kickoff as a missed
 * pp-done and completes the frame; _wait_for_idle() returns without waiting
 * when it holds (834-841), and the 1761 test only routes to that check. r2
 * read BIT(0) as busy and skipped on 1; the live r2 sample read 1 on all six
 * CTLs, five of them unrouted. r3: the routed CTL must read BIT(0) == 1.
 */
#define G0Q_CTL_STATUS(n) (G0Q_CTL(n) + 0x064u)
#define G0Q_CTL_IDLE BIT(0)
#define G0Q_INTF1 0x0ae36000u
#define G0Q_INTF1_FRAME_COUNT (G0Q_INTF1 + 0x0acu)
#define G0Q_INTF1_STATUS (G0Q_INTF1 + 0x26cu) /* BIT(0): timing engine on */
#define G0Q_INTF1_TE_VSYNC (G0Q_INTF1 + 0x288u) /* INTF_TEAR_SYNC_CONFIG_VSYNC */
#define G0Q_INTF1_TEAR_LINE (G0Q_INTF1 + 0x2b0u) /* write-pointer line count */
#define G0Q_INTF1_AUTOREFRESH (G0Q_INTF1 + 0x2b4u) /* INTF_TEAR_AUTOREFRESH_CONFIG */
/* connect_external_te(false) clears BIT(20) only (sde_hw_intf.c 746-765);
 * autorefresh disable clears BIT(31) only, [15:0] is the frame count (658-692). */
#define G0Q_TE_EXTERNAL BIT(20)
#define G0Q_AR_ENABLE BIT(31)
#define G0Q_AR_KNOWN (G0Q_AR_ENABLE | GENMASK(15, 0))
/* Stock FHD panel height (g0q_kor_singlex_w00_r12.dts 9194-9198). A frame is
 * in flight while 0 < (TEAR_LINE & 0xffff) < vdisplay (sde_encoder_phys_cmd.c
 * 760-764, sde_hw_intf.c 786-790). */
#define G0Q_VDISPLAY 2340u
#define G0Q_LINE_MASK 0xffffu
#define G0Q_DRAIN_POLL_US 2000	/* vendor and mainline poll spacing */
#define G0Q_DRAIN_BUDGET_MS 200	/* vendor default kickoff timeout */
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
/* COMMAND_MODE_MDP_STREAM0_TOTAL: [31:16] programmed height (dsi_ctrl_hw_cmn.c
 * 645-650). Recorded only: the vendor may program an ROI height there. */
#define DSI_STREAM0_TOTAL G0Q_D(0x05c)
#define DSI_ACK_ERR G0Q_D(0x068)
#define DSI_TRIG_CTRL G0Q_D(0x084)
#define DSI_SW_TRIGGER G0Q_D(0x090)
#define DSI_LANE_STATUS G0Q_D(0x0a8)
#define DSI_DLN0_PHY_ERR G0Q_D(0x0b4)
#define DSI_TIMEOUT G0Q_D(0x0c0)
#define DSI_DMA_SCHED G0Q_D(0x100)
#define DSI_DMA_SCHED2 G0Q_D(0x104)
#define DSI_ERR_INT_MASK0 G0Q_D(0x10c) /* read only: no IRQ path is used */
#define DSI_INT_CTRL G0Q_D(0x110)
#define DSI_SOFT_RESET G0Q_D(0x118) /* never accessed */
#define DSI_CLK_CTRL G0Q_D(0x11c)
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
/* Sticky overflow latches, W1C exactly as dsi_ctrl_hw_cmn.c 1715/1728-1737. */
#define G0Q_FIFO_OVERFLOW (BIT(10) | BIT(18) | BIT(22) | BIT(26) | BIT(30)) /* 0x44440400 */
#define G0Q_LANE_FIFOS_EMPTY (BIT(12) | BIT(16) | BIT(20) | BIT(24) | BIT(28))
#define G0Q_ACK_ERRORS (BIT(15) | BIT(16) | BIT(17) | BIT(20) | BIT(23) | BIT(24))
#define G0Q_DLN0_ERRORS (BIT(0) | BIT(4) | BIT(8) | BIT(12) | BIT(16))
#define G0Q_TIMEOUT_ERRORS (BIT(0) | BIT(4) | BIT(8))
#define G0Q_PLL_UNLOCKED BIT(16)
/* CLK_CTRL bits the vendor host setup turns on (dsi_ctrl_hw_cmn.c 133). */
#define G0Q_DSI_CLKS_ON 0x23fu
/* TRIG_CTRL fields known to this sender: DMA[2:0], MDP[6:4], STREAM[9:8], BLOCK[12], TE[31]. */
#define G0Q_TRIG_KNOWN (GENMASK(2, 0) | GENMASK(6, 4) | GENMASK(9, 8) | BIT(12) | BIT(31))
#define G0Q_TRIG_SW 4u
/* COMMAND_MODE_DMA_CTRL: kickoff_command() clears 24/29, kickoff_fifo_command()
 * clears 31/30/26 for a non-broadcast, master-less HS send, both set 28. */
#define G0Q_DMA_CTRL_CLEAR (BIT(31) | BIT(30) | BIT(29) | BIT(26) | BIT(24))
#define G0Q_DMA_EMBEDDED BIT(28)
#define G0Q_DONE_BUDGET_US 5000 /* vendor dsi_ctrl_hw_cmn_poll_dma_status() */
#define G0Q_POLL_US 10
/*
 * Two INTF1 frame/write-pointer samples this far apart must match. 50 ms is
 * at least two frame periods for every host refresh rate down to 40 Hz (the
 * splash path runs the panel at 60 Hz). Rechecks compare a single sample
 * against the admitted second sample instead: equality over the whole elapsed
 * interval is a longer window than another 50 ms pause.
 */
#define G0Q_STABLE_MS 50

/* DISPCC (dispcc-sm8450.c 829-1664, BCR 1763): GDSCR, block reset, CBCRs. */
#define G0Q_CC_GDSC 0x9000u
#define G0Q_CC_BCR 0x8000u
#define G0Q_CC_AHB 0x80a4u
#define G0Q_CC_MDP 0x800cu
#define G0Q_CC_BYTE0 0x8028u
#define G0Q_CC_BYTE0_INTF 0x802cu
#define G0Q_CC_PCLK0 0x8004u
#define G0Q_CC_ESC0 0x8038u
#define G0Q_CC_VSYNC 0x8024u
#define G0Q_GDSC_PWR_ON BIT(31)
#define G0Q_BCR_ASSERTED BIT(0)
#define G0Q_CBCR_OFF BIT(31)
#define G0Q_CBCR_HWCG BIT(1)
#define G0Q_CBCR_EN BIT(0)

enum g0q_word {
	/* Gate: DISPCC GDSC, block reset and required branches. */
	W_GDSC, W_CC_BCR, W_AHB, W_MDP, W_BYTE0, W_BYTE0_INTF, W_PCLK0, W_ESC0,
	/* Gate: GCC display AHB/HF AXI CBCRs and GCC_DISPLAY_BCR (owner regmap),
	 * clk framework HF AXI enable state (1/0). */
	W_GCC_AHB, W_GCC_HF_AXI, W_GCC_BCR, W_GCC_AXI_FW,
	/* DISPCC record-only branch/RCG words. */
	W_MDP_LUT, W_VSYNC, W_MDP_RCG_CMD, W_MDP_RCG_CFG, W_BYTE0_RCG_CMD,
	W_BYTE0_RCG_CFG, W_PCLK0_RCG_CMD, W_PCLK0_RCG_CFG,
	/* Pre-drain read set: DSI0 version, then DPU */
	W_HW_VERSION,
	W_CTL0, W_CTL1, W_CTL2, W_CTL3, W_CTL4, W_CTL5,
	W_CTLS0, W_CTLS1, W_CTLS2, W_CTLS3, W_CTLS4, W_CTLS5,
	W_TE, W_AUTOREFRESH, W_INTF_STATUS, W_FRAME, W_TEAR,
	/* DSI0 */
	W_CTRL, W_STATUS, W_FIFO, W_DMA_CTRL, W_DMA_LEN, W_STREAM_TOTAL, W_ACK, W_TRIG,
	W_LANE, W_DLN0, W_TIMEOUT, W_SCHED, W_SCHED2, W_ERRMASK, W_INT, W_CLK_CTRL,
	W_CLK, W_TPG, W_TPG_FIFO, W_CPHY, W_SPLIT, W_VERSION,
	/* PHY/PLL */
	W_PLL_CNTRL, W_PLL_STATUS,
	/* Second pre-drain INTF1 sample, G0Q_STABLE_MS later (recorded only). */
	W_FRAME2, W_TEAR2,
	/* Drain: the two INTF1 words read right before the writes, their
	 * readbacks, line-poll count, elapsed us, last write-pointer and frame
	 * count, stability-window poll count, first failure and its raw value. */
	W_TE_SAVED, W_AR_SAVED, W_TE_RB, W_AR_RB, W_DRAIN_POLLS, W_DRAIN_US,
	W_DRAIN_LINE, W_DRAIN_FRAME, W_WINDOW_POLLS, W_DRAIN_FAIL, W_DRAIN_FAIL_VAL,
	/* Post-drain read set (same order as W_HW_VERSION..W_PLL_STATUS), taken
	 * at the end of the stability window; the rechecks compare against it. */
	W_POST, W_POST_LAST = W_POST + W_PLL_STATUS - W_HW_VERSION,
	/* Before packet 1: TPG FIFO status after its local clear, FIFO_STATUS
	 * after the sticky overflow W1C. */
	W_TPG_FIFO_CLEARED, W_FIFO_CLEARED,
	/* Per packet: last INT_CTRL, FIFO_STATUS, elapsed microseconds. */
	W_PKT, W_FINAL_STATUS = W_PKT + 12, W_FINAL_FIFO, W_FINAL_INT_PRE,
	W_FINAL_FIFO_CLEARED, W_FINAL_INT,
	/* Last error-bank sample taken during an admitted transaction. */
	W_E_ACK, W_E_DLN0, W_E_TIMEOUT, W_E_CLK,
	/* Failed recheck: packet << 8 | word index, and the new raw value. */
	W_RECHECK, W_RECHECK_VAL,
	W_ICC_RC, W_FLAGS, G0Q_WORDS
};
#define G0Q_GATE_WORDS (W_GCC_AXI_FW + 1)
#define G0Q_ADMISSION_WORDS (W_TEAR2 + 1)
#define G0Q_POST(w) (W_POST + (w) - W_HW_VERSION)

/* W_DRAIN_FAIL = code << 16 | word index (or, for G0Q_DF_POST, the skip). */
enum g0q_drain_failure {
	G0Q_DF_TE_READBACK = 1, G0Q_DF_AR_READBACK, G0Q_DF_TIMEOUT, G0Q_DF_GATE,
	G0Q_DF_COUNTER, G0Q_DF_READBACK, G0Q_DF_ROUTE, G0Q_DF_IDLE, G0Q_DF_POST,
	G0Q_DF_DRIFT, G0Q_DF_READ, G0Q_DF_AR_CONFIG,
	G0Q_DF_LINK,	/* sequencer predicate/link refusal after the claim wrote INTF1 */
};

enum g0q_outcome {
	G0Q_PENDING, G0Q_DONE,
	G0Q_SKIP_NODE, G0Q_SKIP_DRIVER_BOUND, G0Q_SKIP_REGION, G0Q_SKIP_POWER,
	G0Q_SKIP_ICC, G0Q_SKIP_GCC, G0Q_SKIP_IRQ, G0Q_SKIP_MAP, G0Q_SKIP_CLOCK,
	G0Q_SKIP_READ, G0Q_SKIP_VERSION, G0Q_SKIP_ROUTE, G0Q_SKIP_AUTOREFRESH,
	G0Q_SKIP_SCANOUT, G0Q_SKIP_DSI_CLOCK, G0Q_SKIP_MODE, G0Q_SKIP_BUSY,
	G0Q_SKIP_ULPS, G0Q_SKIP_PLL, G0Q_SKIP_ERROR, G0Q_SKIP_FIFO, G0Q_SKIP_TRIGGER,
	G0Q_SKIP_LINK,
	G0Q_ABORT_CLOCK, G0Q_ABORT_STATE, G0Q_ABORT_ERROR, G0Q_ABORT_TIMEOUT,
	G0Q_ABORT_ACK, G0Q_ABORT_FINAL, G0Q_ABORT_DRAIN, G0Q_FAIL_WHITELIST, G0Q_OUTCOMES
};

static const char *const g0q_outcome_name[G0Q_OUTCOMES] = {
	"PENDING", "DONE",
	"SKIP_NODE", "SKIP_DRIVER_BOUND", "SKIP_REGION", "SKIP_POWER",
	"SKIP_ICC", "SKIP_GCC", "SKIP_IRQ", "SKIP_MAP", "SKIP_CLOCK",
	"SKIP_READ", "SKIP_VERSION", "SKIP_ROUTE", "SKIP_AUTOREFRESH",
	"SKIP_SCANOUT", "SKIP_DSI_CLOCK", "SKIP_MODE", "SKIP_BUSY",
	"SKIP_ULPS", "SKIP_PLL", "SKIP_ERROR", "SKIP_FIFO", "SKIP_TRIGGER",
	"SKIP_LINK",
	"ABORT_CLOCK", "ABORT_STATE", "ABORT_ERROR", "ABORT_TIMEOUT",
	"ABORT_ACK", "ABORT_FINAL", "ABORT_DRAIN", "FAIL_WHITELIST",
};

enum g0q_stage {
	G0Q_ST_LOADED = 1, G0Q_ST_OVERLAY, G0Q_ST_PROBE, G0Q_ST_OWNERS, G0Q_ST_REGIONS,
	G0Q_ST_LEASE, G0Q_ST_MAPPED, G0Q_ST_GATED, G0Q_ST_DRAINING, G0Q_ST_DRAINED,
	G0Q_ST_ADMITTED, G0Q_ST_SENDING, G0Q_ST_SENT, G0Q_ST_RESTORED,
};

/* FLAGS word. */
#define G0Q_F_ANY_WRITE BIT(0)
#define G0Q_F_REGIONS_HELD BIT(1)
#define G0Q_F_REGIONS_RELEASED BIT(2)
#define G0Q_F_RESTORED BIT(3)
#define G0Q_F_LEASE_KEPT BIT(4)
#define G0Q_F_MMIO_STOPPED BIT(5)
#define G0Q_F_GATE2_FAILED BIT(6)	/* clocks lost during the stability pause */
#define G0Q_F_PRE_TX_CLEAN BIT(7)	/* TPG FIFO and sticky overflow cleared */
#define G0Q_F_TRIGGERED(n) BIT(8 + (n))
#define G0Q_F_FIFO_CLEANED(n) BIT(12 + (n))
#define G0Q_F_FINAL_OVERFLOW_CLEARED BIT(16)
#define G0Q_F_TE_WRITTEN BIT(17)	/* INTF1 external TE disconnected */
#define G0Q_F_AR_WRITTEN BIT(18)	/* INTF1 autorefresh enable cleared */
#define G0Q_F_AR_INHERITED_OFF BIT(19)	/* nothing to drain: no INTF write */
#define G0Q_F_DRAINED BIT(20)		/* post-drain admission passed */
#define G0Q_F_INTF_WRITE (G0Q_F_TE_WRITTEN | G0Q_F_AR_WRITTEN)

struct g0q_off_ctx;

struct g0q_off_io {
	u32 (*rd)(struct g0q_off_ctx *ctx, u32 pa);
	void (*wr)(struct g0q_off_ctx *ctx, u32 pa, u32 val);
	/*
	 * GCC display branch and block-reset words read through the GCC
	 * driver's own regmap, and the clk framework's enable state of
	 * gcc_disp_hf_axi_clk. Read only. Nonzero on any read failure.
	 */
	int (*upstream)(struct g0q_off_ctx *ctx, u32 *ahb, u32 *hf_axi, u32 *bcr, bool *axi_fw);
};

/* Each returns 0 or a g0q_outcome and must perform no downstream MMIO. */
struct g0q_off_env {
	int (*owners)(struct g0q_off_ctx *ctx);	/* OF identity, no bound driver */
	int (*lease)(struct g0q_off_ctx *ctx);	/* MMCX, cpu-cfg, GCC, IRQ; kept for boot */
	int (*map)(struct g0q_off_ctx *ctx);	/* map only the used windows */
	void (*finish)(struct g0q_off_ctx *ctx); /* drop locks/maps/DISPCC; never power down */
};

#define G0Q_REGIONS 7
struct g0q_off_ctx {
	const struct g0q_off_io *io;
	const struct g0q_off_env *env;
	void *priv;
	struct resource *held[G0Q_REGIONS];
	struct g0q_panel_attempt attempt;
	struct mipi_dsi_host host;
	struct mipi_dsi_device dsi;
	struct mipi_dsi_host_ops host_ops;
	int outcome, rc;
	unsigned int stage, sent, hw_done;
	u32 saved_dma_ctrl, saved_dma_len, saved_int_en, admitted_latches;
	/* INTF1 words read right before the drain writes, and the values the
	 * two registers must hold from then on (written or inherited). */
	u32 saved_te, saved_ar, expect_te, expect_ar;
	bool drain_armed;	/* the two INTF1 writes are admissible */
	u32 words[G0Q_WORDS];
	u32 scratch[G0Q_WORDS];
	DECLARE_BITMAP(valid, G0Q_WORDS);
	bool stopped;
};

static const struct { u32 start, size; } g0q_regions[G0Q_REGIONS] = {
	{ G0Q_MDSS, 0x1000 }, { G0Q_DPU, 0x8f000 }, { G0Q_VBIF, 0x3000 },
	{ G0Q_DSI0, 0x400 }, { G0Q_PHY, 0x200 }, { G0Q_LANES, 0x280 }, { G0Q_PLL, 0x260 },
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

/*
 * The only writes, each restricted to the values this sender issues. The two
 * INTF1 words: once each, only while the drain is armed, only when the saved
 * word has the bit set, and only as the saved word with that one bit cleared.
 */
static bool g0q_off_writable(const struct g0q_off_ctx *ctx, u32 pa, u32 v)
{
	switch (pa) {
	case G0Q_INTF1_TE_VSYNC:
		return ctx->drain_armed && !(ctx->words[W_FLAGS] & G0Q_F_TE_WRITTEN) &&
		       (ctx->saved_te & G0Q_TE_EXTERNAL) && v == (ctx->saved_te & ~G0Q_TE_EXTERNAL);
	case G0Q_INTF1_AUTOREFRESH:
		return ctx->drain_armed && !(ctx->words[W_FLAGS] & G0Q_F_AR_WRITTEN) &&
		       (ctx->saved_ar & G0Q_AR_ENABLE) && v == (ctx->saved_ar & ~G0Q_AR_ENABLE);
	case DSI_INT_CTRL:	/* enables, and W1C of DMA_DONE only */
		return !(v & G0Q_INT_STATUS & ~G0Q_DMA_DONE);
	case DSI_TPG_CTRL:
		return v == 0 || v == G0Q_TPG_FIFO_MODE;
	case DSI_TPG_FIFO_RESET:
		return v <= 1;
	case DSI_SW_TRIGGER:
		return v == 1;
	case DSI_FIFO_STATUS:	/* sticky overflow W1C, nothing else */
		return v == G0Q_FIFO_OVERFLOW;
	case DSI_TPG_DMA_INIT: case DSI_DMA_CTRL: case DSI_DMA_LEN:
		return true;
	}
	return false;
}

static void g0q_wr(struct g0q_off_ctx *ctx, u32 pa, u32 v)
{
	if (WARN_ON(!g0q_off_writable(ctx, pa, v) || ctx->stopped))
		return;
	ctx->words[W_FLAGS] |= G0Q_F_ANY_WRITE;
	ctx->io->wr(ctx, pa, v);
	if (pa == G0Q_INTF1_TE_VSYNC)
		ctx->words[W_FLAGS] |= G0Q_F_TE_WRITTEN;
	if (pa == G0Q_INTF1_AUTOREFRESH)
		ctx->words[W_FLAGS] |= G0Q_F_AR_WRITTEN;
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

/* DISPCC branch: enabled and not halted. */
static bool g0q_branch_on(u32 v)
{
	return (v & G0Q_CBCR_EN) && !(v & G0Q_CBCR_OFF);
}

/* GCC branch: enabled; CLK_OFF is meaningless in HW clock gating mode
 * (clk-branch.c 17-26, 72). */
static bool g0q_gcc_branch_on(u32 v)
{
	return (v & G0Q_CBCR_EN) && (!(v & G0Q_CBCR_OFF) || (v & G0Q_CBCR_HWCG));
}

/*
 * Safe-access gate, run before every group of display MMIO and on every drain
 * and stability-window poll. GCC words come from the GCC driver's regmap and
 * clk framework (no display MMIO); DISPCC is read next. Any failure stops all
 * further MMIO. r3: the VSYNC branch (0x8024, dispcc-sm8450.c 829-833) is
 * required as well, (CBCR & 0x80000001) == 1, because the drain relies on the
 * INTF tear/VSYNC state machine.
 */
static int g0q_gate(struct g0q_off_ctx *ctx, bool record)
{
	static const struct { u16 off; u8 w; } req[] = {
		{ G0Q_CC_AHB, W_AHB }, { G0Q_CC_MDP, W_MDP }, { G0Q_CC_BYTE0, W_BYTE0 },
		{ G0Q_CC_BYTE0_INTF, W_BYTE0_INTF }, { G0Q_CC_PCLK0, W_PCLK0 },
		{ G0Q_CC_ESC0, W_ESC0 }, { G0Q_CC_VSYNC, W_VSYNC },
	};
	static const struct { u16 off; u8 w; } rec[] = {
		{ 0x801c, W_MDP_LUT }, { 0x80ec, W_MDP_RCG_CMD }, { 0x80f0, W_MDP_RCG_CFG },
		{ 0x8134, W_BYTE0_RCG_CMD }, { 0x8138, W_BYTE0_RCG_CFG },
		{ 0x80bc, W_PCLK0_RCG_CMD }, { 0x80c0, W_PCLK0_RCG_CFG },
	};
	u32 ahb = ~0U, axi = ~0U, bcr = ~0U, v;
	bool axi_fw = false;
	unsigned int i;
	int up = ctx->io->upstream(ctx, &ahb, &axi, &bcr, &axi_fw);

	if (record) {
		g0q_set(ctx, W_GCC_AHB, ahb);
		g0q_set(ctx, W_GCC_HF_AXI, axi);
		g0q_set(ctx, W_GCC_BCR, bcr);
		g0q_set(ctx, W_GCC_AXI_FW, axi_fw);
	}
	if (up || !g0q_gcc_branch_on(ahb) || !g0q_gcc_branch_on(axi) || !axi_fw ||
	    (bcr & G0Q_BCR_ASSERTED))
		goto off;
	v = g0q_rd(ctx, G0Q_DISPCC + G0Q_CC_GDSC, record ? W_GDSC : -1);
	if (!(v & G0Q_GDSC_PWR_ON))
		goto off;
	v = g0q_rd(ctx, G0Q_DISPCC + G0Q_CC_BCR, record ? W_CC_BCR : -1);
	if (v & G0Q_BCR_ASSERTED)
		goto off;
	for (i = 0; i < ARRAY_SIZE(req); i++) {
		v = g0q_rd(ctx, G0Q_DISPCC + req[i].off, record ? req[i].w : -1);
		if (!g0q_branch_on(v))
			goto off;
	}
	if (record)
		for (i = 0; i < ARRAY_SIZE(rec); i++)
			g0q_rd(ctx, G0Q_DISPCC + rec[i].off, rec[i].w);
	return 0;
off:
	ctx->stopped = true;
	ctx->words[W_FLAGS] |= G0Q_F_MMIO_STOPPED;
	return -EIO;
}

/* The full admission read set, in one fixed order, into s[] by word index. */
static void g0q_snapshot(struct g0q_off_ctx *ctx, u32 *s)
{
	static const struct { u32 pa; u8 w; } reads[] = {
		{ DSI_HW_VERSION, W_HW_VERSION },
		{ G0Q_CTL_INTF_ACTIVE(0), W_CTL0 }, { G0Q_CTL_INTF_ACTIVE(1), W_CTL1 },
		{ G0Q_CTL_INTF_ACTIVE(2), W_CTL2 }, { G0Q_CTL_INTF_ACTIVE(3), W_CTL3 },
		{ G0Q_CTL_INTF_ACTIVE(4), W_CTL4 }, { G0Q_CTL_INTF_ACTIVE(5), W_CTL5 },
		{ G0Q_CTL_STATUS(0), W_CTLS0 }, { G0Q_CTL_STATUS(1), W_CTLS1 },
		{ G0Q_CTL_STATUS(2), W_CTLS2 }, { G0Q_CTL_STATUS(3), W_CTLS3 },
		{ G0Q_CTL_STATUS(4), W_CTLS4 }, { G0Q_CTL_STATUS(5), W_CTLS5 },
		{ G0Q_INTF1_TE_VSYNC, W_TE },
		{ G0Q_INTF1_AUTOREFRESH, W_AUTOREFRESH }, { G0Q_INTF1_STATUS, W_INTF_STATUS },
		{ G0Q_INTF1_FRAME_COUNT, W_FRAME }, { G0Q_INTF1_TEAR_LINE, W_TEAR },
		{ DSI_CTRL, W_CTRL }, { DSI_STATUS, W_STATUS }, { DSI_FIFO_STATUS, W_FIFO },
		{ DSI_DMA_CTRL, W_DMA_CTRL }, { DSI_DMA_LEN, W_DMA_LEN },
		{ DSI_STREAM0_TOTAL, W_STREAM_TOTAL }, { DSI_ACK_ERR, W_ACK },
		{ DSI_TRIG_CTRL, W_TRIG }, { DSI_LANE_STATUS, W_LANE },
		{ DSI_DLN0_PHY_ERR, W_DLN0 }, { DSI_TIMEOUT, W_TIMEOUT },
		{ DSI_DMA_SCHED, W_SCHED }, { DSI_DMA_SCHED2, W_SCHED2 },
		{ DSI_ERR_INT_MASK0, W_ERRMASK }, { DSI_INT_CTRL, W_INT },
		{ DSI_CLK_CTRL, W_CLK_CTRL }, { DSI_CLK_STATUS, W_CLK }, { DSI_TPG_CTRL, W_TPG },
		{ DSI_TPG_FIFO_STATUS, W_TPG_FIFO }, { DSI_CPHY, W_CPHY },
		{ DSI_SPLIT, W_SPLIT }, { DSI_VERSION, W_VERSION },
		{ G0Q_PHY_CMN_PLL_CNTRL, W_PLL_CNTRL }, { G0Q_PLL_STATUS_ONE, W_PLL_STATUS },
	};
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(reads); i++)
		s[reads[i].w] = ctx->io->rd(ctx, reads[i].pa);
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

static int g0q_routed_ctl(const u32 *ctl)
{
	unsigned int i;

	for (i = 0; i < 6; i++)
		if (ctl[i] == BIT(1))
			return i;
	return 0;
}

/*
 * Errors in a raw sample. The aggregate INT_CTRL error and every error-bank
 * bit always count; sticky FIFO overflow latches count unless the caller will
 * W1C them before the first trigger (admission and the packet-1 recheck).
 */
static bool g0q_errors(u32 intr, u32 fifo, u32 status, u32 ack, u32 dln0, u32 tmo, u32 clk,
		       bool stale_overflow_ok)
{
	u32 fifo_err = G0Q_FIFO_ERRORS & ~(stale_overflow_ok ? G0Q_FIFO_OVERFLOW : 0);

	return (intr & G0Q_INT_ERROR) || (fifo & fifo_err) || (status & BIT(31)) ||
	       (ack & G0Q_ACK_ERRORS) || (dln0 & G0Q_DLN0_ERRORS) ||
	       (tmo & G0Q_TIMEOUT_ERRORS) || (clk & G0Q_PLL_UNLOCKED);
}

static int g0q_sample_errors(struct g0q_off_ctx *ctx, u32 intr, u32 fifo, u32 status)
{
	u32 ack = g0q_rd(ctx, DSI_ACK_ERR, W_E_ACK);
	u32 dln0 = g0q_rd(ctx, DSI_DLN0_PHY_ERR, W_E_DLN0);
	u32 tmo = g0q_rd(ctx, DSI_TIMEOUT, W_E_TIMEOUT);
	u32 clk = g0q_rd(ctx, DSI_CLK_STATUS, W_E_CLK);

	return g0q_errors(intr, fifo, status, ack, dln0, tmo, clk, false) ? -EIO : 0;
}

/* Write pointer outside a frame: 0 or >= vdisplay. */
static bool g0q_line_idle(u32 tear)
{
	u32 line = tear & G0Q_LINE_MASK;

	return !line || line >= G0Q_VDISPLAY;
}

/* The routed CTL scheduler reads idle: BIT(0) set (see G0Q_CTL_STATUS). */
static bool g0q_ctl_idle(const u32 *s)
{
	return s[W_CTLS0 + g0q_routed_ctl(&s[W_CTL0])] & G0Q_CTL_IDLE;
}

/*
 * Admission predicate over one full read set s[]. Raw INT_CTRL status latches
 * other than the aggregate error (stale CMD/stream frame-done, DESKEW, DMA_DONE
 * from the bootloader splash) do not refuse: DMA_DONE is W1C-cleared before
 * arming and the rest must stay unchanged. BLOCK_DMA_WITHIN_FRAME and any MDP
 * trigger selection are accepted; scanout activity is refused instead.
 *
 * Pre-drain (post == false): ownership, version, route, video timing engine,
 * DSI clock/mode/lane/PLL, hard errors, TPG and trigger, exactly as r2. An
 * enabled autorefresh is not a refusal any more; a word with bits outside
 * enable and frame count is. Checks that depend on the last inherited frame
 * (autorefresh off, routed CTL idle, write pointer outside a frame, DSI busy,
 * lane FIFOs empty) are deferred to the post-drain read set (post == true).
 */
static int g0q_judge(const u32 *s, bool stale_overflow_ok, bool post)
{
	unsigned int i;
	u32 trig = s[W_TRIG];
	static const u8 all[] = {
		W_HW_VERSION, W_CTL0, W_CTL1, W_CTL2, W_CTL3, W_CTL4, W_CTL5, W_CTLS0, W_CTLS1,
		W_CTLS2, W_CTLS3, W_CTLS4, W_CTLS5, W_TE, W_AUTOREFRESH, W_INTF_STATUS, W_FRAME,
		W_TEAR, W_CTRL, W_STATUS, W_FIFO, W_DMA_CTRL, W_DMA_LEN, W_STREAM_TOTAL, W_ACK,
		W_TRIG, W_LANE, W_DLN0, W_TIMEOUT, W_SCHED, W_SCHED2, W_ERRMASK, W_INT, W_CLK_CTRL,
		W_CLK, W_TPG, W_TPG_FIFO, W_CPHY, W_SPLIT, W_VERSION, W_PLL_CNTRL, W_PLL_STATUS,
	};

	for (i = 0; i < ARRAY_SIZE(all); i++)
		if (s[all[i]] == ~0U)
			return G0Q_SKIP_READ;
	if (s[W_HW_VERSION] != G0Q_DSI_V26)
		return G0Q_SKIP_VERSION;
	if (g0q_route(&s[W_CTL0]))
		return G0Q_SKIP_ROUTE;
	if ((s[W_AUTOREFRESH] & ~G0Q_AR_KNOWN) || (post && (s[W_AUTOREFRESH] & G0Q_AR_ENABLE)))
		return G0Q_SKIP_AUTOREFRESH;
	/* Video timing engine on (dpu_hw_intf.c 333). Post-drain also: routed
	 * CTL scheduler idle, write pointer outside a frame. */
	if ((s[W_INTF_STATUS] & BIT(0)) ||
	    (post && (!g0q_ctl_idle(s) || !g0q_line_idle(s[W_TEAR]))))
		return G0Q_SKIP_SCANOUT;
	if ((s[W_CLK_CTRL] & G0Q_DSI_CLKS_ON) != G0Q_DSI_CLKS_ON)
		return G0Q_SKIP_DSI_CLOCK;
	if ((s[W_CTRL] & 0x1f7) != 0x1f5)	/* CMD_MODE_EN, 4 lanes + clock, no video */
		return G0Q_SKIP_MODE;
	/* Engine busy [4:0]; contention BIT(31) is a hard error below. */
	if (post && (s[W_STATUS] & GENMASK(4, 0)))
		return G0Q_SKIP_BUSY;
	if ((s[W_LANE] & GENMASK(12, 8)) != GENMASK(12, 8))
		return G0Q_SKIP_ULPS;
	if (!(s[W_PLL_CNTRL] & BIT(0)) || !(s[W_PLL_STATUS] & BIT(0)))
		return G0Q_SKIP_PLL;
	/* DLN0_PHY_ERR gates bits 0/4/8/12/16 only; others are kept raw. */
	if (g0q_errors(s[W_INT], s[W_FIFO], s[W_STATUS], s[W_ACK], s[W_DLN0], s[W_TIMEOUT],
		       s[W_CLK], stale_overflow_ok))
		return G0Q_SKIP_ERROR;
	if (s[W_TPG] || (post && (s[W_FIFO] & G0Q_LANE_FIFOS_EMPTY) != G0Q_LANE_FIFOS_EMPTY))
		return G0Q_SKIP_FIFO;
	if ((trig & ~G0Q_TRIG_KNOWN) || (trig & GENMASK(2, 0)) != G0Q_TRIG_SW ||
	    (trig & GENMASK(9, 8)) || (s[W_SCHED] & BIT(28)) || (s[W_SPLIT] & BIT(0)) ||
	    (s[W_CPHY] & BIT(0)) || (s[W_DMA_CTRL] & BIT(31)))
		return G0Q_SKIP_TRIGGER;
	return 0;
}

/* Configuration words that must not change from the pre-drain read set to the
 * post-drain one, nor from the post-drain one to each packet recheck. */
static const u8 g0q_same[] = {
	W_HW_VERSION, W_CTL0, W_CTL1, W_CTL2, W_CTL3, W_CTL4, W_CTL5, W_INTF_STATUS,
	W_CTRL, W_STREAM_TOTAL, W_TRIG, W_SCHED, W_SCHED2, W_ERRMASK, W_CLK_CTRL, W_CPHY,
	W_SPLIT, W_VERSION, W_PLL_CNTRL,
};

/*
 * Record the first drain/settle failure. Returns the outcome a run that has
 * not written any INTF1 word reports; after an INTF1 write the claim turns
 * every failure into ABORT_DRAIN instead.
 */
static int g0q_drain_fail(struct g0q_off_ctx *ctx, unsigned int code, unsigned int w, u32 v,
			  int skip)
{
	if (!test_bit(W_DRAIN_FAIL, ctx->valid)) {
		g0q_set(ctx, W_DRAIN_FAIL, code << 16 | w);
		g0q_set(ctx, W_DRAIN_FAIL_VAL, v);
	}
	return skip;
}

static void g0q_sleep_poll(void)
{
	usleep_range(G0Q_DRAIN_POLL_US, G0Q_DRAIN_POLL_US + 500);
}

/*
 * FYG8 autorefresh disable sequence 1 (sde_encoder_phys_cmd.c 1849-1885,
 * 1961-1984) without the TE reconnect, the debug-bus sequence 2 or any reset:
 * save both INTF1 words, clear external TE BIT(20) if set, clear autorefresh
 * BIT(31), read each back, then poll the write pointer every 2 ms (sleepable)
 * until it leaves the frame, at most 200 ms. The gate, VSYNC included, runs
 * before every poll. Nothing is written when autorefresh is already off.
 */
static int g0q_drain(struct g0q_off_ctx *ctx)
{
	unsigned int polls = 0;
	u32 te, ar, v, tear;
	ktime_t start;

	te = g0q_rd(ctx, G0Q_INTF1_TE_VSYNC, W_TE_SAVED);
	ar = g0q_rd(ctx, G0Q_INTF1_AUTOREFRESH, W_AR_SAVED);
	if (te == ~0U || ar == ~0U)
		return g0q_drain_fail(ctx, G0Q_DF_READ, te == ~0U ? W_TE : W_AUTOREFRESH, ~0U,
				      G0Q_SKIP_READ);
	if (ar & ~G0Q_AR_KNOWN)
		return g0q_drain_fail(ctx, G0Q_DF_AR_CONFIG, W_AUTOREFRESH, ar, G0Q_SKIP_AUTOREFRESH);
	ctx->expect_te = te;
	ctx->expect_ar = ar;
	if (!(ar & G0Q_AR_ENABLE)) {
		ctx->words[W_FLAGS] |= G0Q_F_AR_INHERITED_OFF;
		return 0;
	}

	ctx->stage = G0Q_ST_DRAINING;
	ctx->saved_te = te;
	ctx->saved_ar = ar;
	ctx->drain_armed = true;
	if (te & G0Q_TE_EXTERNAL) {
		ctx->expect_te = te & ~G0Q_TE_EXTERNAL;
		g0q_wr(ctx, G0Q_INTF1_TE_VSYNC, ctx->expect_te);
		wmb();
	}
	v = g0q_rd(ctx, G0Q_INTF1_TE_VSYNC, W_TE_RB);
	if (v != ctx->expect_te) {
		ctx->drain_armed = false;
		return g0q_drain_fail(ctx, G0Q_DF_TE_READBACK, W_TE, v, G0Q_SKIP_SCANOUT);
	}
	ctx->expect_ar = ar & ~G0Q_AR_ENABLE;
	g0q_wr(ctx, G0Q_INTF1_AUTOREFRESH, ctx->expect_ar);
	wmb();
	ctx->drain_armed = false;	/* no further INTF1 write is admissible */
	v = g0q_rd(ctx, G0Q_INTF1_AUTOREFRESH, W_AR_RB);
	if (v != ctx->expect_ar)
		return g0q_drain_fail(ctx, G0Q_DF_AR_READBACK, W_AUTOREFRESH, v, G0Q_SKIP_SCANOUT);

	start = ktime_get();
	for (;;) {
		s64 us;

		g0q_sleep_poll();
		g0q_set(ctx, W_DRAIN_POLLS, ++polls);
		if (g0q_gate(ctx, false))	/* MMIO now ceased */
			return g0q_drain_fail(ctx, G0Q_DF_GATE, 0, 0, G0Q_SKIP_CLOCK);
		g0q_rd(ctx, G0Q_INTF1_FRAME_COUNT, W_DRAIN_FRAME);
		tear = g0q_rd(ctx, G0Q_INTF1_TEAR_LINE, W_DRAIN_LINE);
		us = ktime_us_delta(ktime_get(), start);
		g0q_set(ctx, W_DRAIN_US, (u32)us);
		if (tear != ~0U && g0q_line_idle(tear))
			break;
		if (us > G0Q_DRAIN_BUDGET_MS * 1000)
			return g0q_drain_fail(ctx, G0Q_DF_TIMEOUT, W_TEAR, tear, G0Q_SKIP_SCANOUT);
	}
	ctx->stage = G0Q_ST_DRAINED;
	return 0;
}

/*
 * Post-drain admission. For G0Q_STABLE_MS, polled every 2 ms behind the gate:
 * both INTF1 words still hold the written (or inherited) values, the single
 * route is unchanged, the routed CTL scheduler is idle, the timing engine is
 * off, DSI STATUS & 0x8000001f is clear, and FRAME_COUNT and the write
 * pointer are constant with the pointer outside a frame. Then the full
 * post-drain read set: the same words again, configuration equal to the
 * pre-drain set, and the post-drain predicates of g0q_judge().
 */
static int g0q_settle(struct g0q_off_ctx *ctx)
{
	u32 *s = ctx->scratch, frame, tear, v;
	unsigned int polls = 0, i, routed = g0q_routed_ctl(&ctx->words[W_CTL0]);
	ktime_t start;
	int skip;

	frame = g0q_rd(ctx, G0Q_INTF1_FRAME_COUNT, -1);
	tear = g0q_rd(ctx, G0Q_INTF1_TEAR_LINE, -1);
	start = ktime_get();
	for (;;) {
		g0q_sleep_poll();
		g0q_set(ctx, W_WINDOW_POLLS, ++polls);
		if (g0q_gate(ctx, false))
			return g0q_drain_fail(ctx, G0Q_DF_GATE, 0, 0, G0Q_SKIP_CLOCK);
		v = g0q_rd(ctx, G0Q_INTF1_TE_VSYNC, -1);
		if (v != ctx->expect_te)
			return g0q_drain_fail(ctx, G0Q_DF_READBACK, W_TE, v, G0Q_SKIP_SCANOUT);
		v = g0q_rd(ctx, G0Q_INTF1_AUTOREFRESH, -1);
		if (v != ctx->expect_ar)
			return g0q_drain_fail(ctx, G0Q_DF_READBACK, W_AUTOREFRESH, v, G0Q_SKIP_SCANOUT);
		for (i = 0; i < 6; i++) {
			v = g0q_rd(ctx, G0Q_CTL_INTF_ACTIVE(i), -1);
			if (v != ctx->words[W_CTL0 + i])
				return g0q_drain_fail(ctx, G0Q_DF_ROUTE, W_CTL0 + i, v, G0Q_SKIP_ROUTE);
		}
		v = g0q_rd(ctx, G0Q_CTL_STATUS(routed), -1);
		if (!(v & G0Q_CTL_IDLE))
			return g0q_drain_fail(ctx, G0Q_DF_IDLE, W_CTLS0 + routed, v, G0Q_SKIP_SCANOUT);
		v = g0q_rd(ctx, G0Q_INTF1_STATUS, -1);
		if (v & BIT(0))
			return g0q_drain_fail(ctx, G0Q_DF_IDLE, W_INTF_STATUS, v, G0Q_SKIP_SCANOUT);
		v = g0q_rd(ctx, DSI_STATUS, -1);
		if (v & (BIT(31) | GENMASK(4, 0)))
			return g0q_drain_fail(ctx, G0Q_DF_IDLE, W_STATUS, v, G0Q_SKIP_BUSY);
		v = g0q_rd(ctx, G0Q_INTF1_FRAME_COUNT, -1);
		if (v != frame)
			return g0q_drain_fail(ctx, G0Q_DF_COUNTER, W_FRAME, v, G0Q_SKIP_SCANOUT);
		v = g0q_rd(ctx, G0Q_INTF1_TEAR_LINE, -1);
		if (v != tear)
			return g0q_drain_fail(ctx, G0Q_DF_COUNTER, W_TEAR, v, G0Q_SKIP_SCANOUT);
		if (!g0q_line_idle(v))
			return g0q_drain_fail(ctx, G0Q_DF_IDLE, W_TEAR, v, G0Q_SKIP_SCANOUT);
		if (ktime_ms_delta(ktime_get(), start) >= G0Q_STABLE_MS)
			break;
	}

	g0q_snapshot(ctx, s);
	for (i = W_HW_VERSION; i <= W_PLL_STATUS; i++)
		g0q_set(ctx, G0Q_POST(i), s[i]);
	if (s[W_FRAME] != frame)
		return g0q_drain_fail(ctx, G0Q_DF_COUNTER, W_FRAME, s[W_FRAME], G0Q_SKIP_SCANOUT);
	if (s[W_TEAR] != tear)
		return g0q_drain_fail(ctx, G0Q_DF_COUNTER, W_TEAR, s[W_TEAR], G0Q_SKIP_SCANOUT);
	if (s[W_TE] != ctx->expect_te)
		return g0q_drain_fail(ctx, G0Q_DF_READBACK, W_TE, s[W_TE], G0Q_SKIP_SCANOUT);
	if (s[W_AUTOREFRESH] != ctx->expect_ar)
		return g0q_drain_fail(ctx, G0Q_DF_READBACK, W_AUTOREFRESH, s[W_AUTOREFRESH],
				      G0Q_SKIP_SCANOUT);
	for (i = 0; i < ARRAY_SIZE(g0q_same); i++)
		if (s[g0q_same[i]] != ctx->words[g0q_same[i]])
			return g0q_drain_fail(ctx, G0Q_DF_DRIFT, g0q_same[i], s[g0q_same[i]],
					      G0Q_SKIP_SCANOUT);
	skip = g0q_judge(s, true, true);
	if (skip)
		return g0q_drain_fail(ctx, G0Q_DF_POST, skip, 0, skip);
	return 0;
}

/*
 * claim_existing(): gate, pre-drain read set and second INTF1 sample,
 * pre-drain admission, drain, post-drain admission. The only writes are the
 * two INTF1 words of the drain.
 */
static int g0q_claim(void *opaque, struct mipi_dsi_device **dsi, struct g0q_dsi0_state *state)
{
	struct g0q_off_ctx *ctx = opaque;
	u32 *s = ctx->scratch;
	unsigned int i;
	int skip;

	if (g0q_gate(ctx, true)) {
		skip = G0Q_SKIP_CLOCK;
		goto reject;
	}
	ctx->stage = G0Q_ST_GATED;
	g0q_snapshot(ctx, s);
	for (i = W_HW_VERSION; i <= W_PLL_STATUS; i++)
		g0q_set(ctx, i, s[i]);
	msleep(G0Q_STABLE_MS);
	if (g0q_gate(ctx, false)) {
		ctx->words[W_FLAGS] |= G0Q_F_GATE2_FAILED;
		skip = G0Q_SKIP_CLOCK;
		goto reject;
	}
	g0q_rd(ctx, G0Q_INTF1_FRAME_COUNT, W_FRAME2);
	g0q_rd(ctx, G0Q_INTF1_TEAR_LINE, W_TEAR2);

	skip = g0q_judge(s, true, false);
	if (!skip && (ctx->words[W_FRAME2] == ~0U || ctx->words[W_TEAR2] == ~0U))
		skip = G0Q_SKIP_READ;
	if (!skip)
		skip = g0q_drain(ctx);
	if (!skip)
		skip = g0q_settle(ctx);
	if (skip)
		goto reject;

	for (i = 0; i < 6; i++)
		state->ctl_intf_active[i] = ctx->words[G0Q_POST(W_CTL0 + i)];
	state->intf1_autorefresh = ctx->words[G0Q_POST(W_AUTOREFRESH)];
	state->dsi_ctrl = ctx->words[G0Q_POST(W_CTRL)];
	state->dsi_status = ctx->words[G0Q_POST(W_STATUS)];
	state->lane_status = ctx->words[G0Q_POST(W_LANE)];

	/* Inherited interrupt-latch baseline and restore values: post-drain. */
	ctx->saved_dma_ctrl = ctx->words[G0Q_POST(W_DMA_CTRL)];
	ctx->saved_dma_len = ctx->words[G0Q_POST(W_DMA_LEN)];
	ctx->saved_int_en = ctx->words[G0Q_POST(W_INT)] & G0Q_INT_ENABLE;
	ctx->admitted_latches = ctx->words[G0Q_POST(W_INT)] & G0Q_INT_STATUS & ~G0Q_DMA_DONE;
	ctx->words[W_FLAGS] |= G0Q_F_DRAINED;
	ctx->stage = G0Q_ST_ADMITTED;
	*dsi = &ctx->dsi;
	return 0;
reject:
	if (ctx->words[W_FLAGS] & G0Q_F_INTF_WRITE) {
		/*
		 * Changed-state abort after an INTF1 write: zero panel packets,
		 * no restore of the saved autorefresh/TE words (re-enabling could
		 * start another fetch in an uncertain state), address custody
		 * kept, first failure and last samples preserved.
		 */
		unsigned int code = ctx->words[W_DRAIN_FAIL] >> 16;

		return g0q_end(ctx, G0Q_ABORT_DRAIN, code == G0Q_DF_TIMEOUT ? -ETIMEDOUT :
			       code == G0Q_DF_GATE ? -EIO : -EBUSY);
	}
	/* No write has happened: drop the address custody, keep the power lease. */
	g0q_release_regions(ctx);
	return g0q_end(ctx, skip, -EBUSY);
}

static int g0q_recheck_fail(struct g0q_off_ctx *ctx, unsigned int n, unsigned int w, u32 v,
			    int outcome, int rc)
{
	g0q_set(ctx, W_RECHECK, n << 8 | w);
	g0q_set(ctx, W_RECHECK_VAL, v);
	return g0q_end(ctx, outcome, rc);
}

/*
 * Recheck before each packet: gate and the full read set again.
 * Configuration words, both INTF1 drain words and the INTF1 frame and
 * write-pointer counters must equal the post-drain read set; status words
 * must pass the post-drain predicates. Reads only.
 */
static int g0q_recheck(struct g0q_off_ctx *ctx, unsigned int n)
{
	u32 *s = ctx->scratch;
	unsigned int i;
	int skip;

	if (g0q_gate(ctx, false))
		return g0q_end(ctx, G0Q_ABORT_CLOCK, -EIO);
	g0q_snapshot(ctx, s);
	g0q_set(ctx, W_PKT + 3 * n, s[W_INT]);
	g0q_set(ctx, W_PKT + 3 * n + 1, s[W_FIFO]);
	for (i = 0; i < ARRAY_SIZE(g0q_same); i++)
		if (s[g0q_same[i]] != ctx->words[G0Q_POST(g0q_same[i])])
			return g0q_recheck_fail(ctx, n, g0q_same[i], s[g0q_same[i]], G0Q_ABORT_STATE, -EBUSY);
	for (i = 0; i < 4; i++) {
		static const u8 drained[] = { W_TE, W_AUTOREFRESH, W_FRAME, W_TEAR };
		unsigned int w = drained[i];

		if (s[w] != ctx->words[G0Q_POST(w)])
			return g0q_recheck_fail(ctx, n, w, s[w], G0Q_ABORT_STATE, -EBUSY);
	}
	skip = g0q_judge(s, n == 0, true);
	if (skip == G0Q_SKIP_ERROR)
		return g0q_recheck_fail(ctx, n, W_INT, s[W_INT], G0Q_ABORT_ERROR, -EIO);
	if (skip)
		return g0q_recheck_fail(ctx, n, 0xff, skip, G0Q_ABORT_STATE, -EBUSY);
	/* Enables as admitted (our DONE enable aside); no new raw latch. */
	if ((s[W_INT] & G0Q_INT_ENABLE & ~G0Q_DMA_DONE_EN) != (ctx->saved_int_en & ~G0Q_DMA_DONE_EN) ||
	    (s[W_INT] & G0Q_INT_STATUS & ~G0Q_DMA_DONE) != ctx->admitted_latches ||
	    (n && (s[W_INT] & G0Q_DMA_DONE)))
		return g0q_recheck_fail(ctx, n, W_INT, s[W_INT], G0Q_ABORT_STATE, -EBUSY);
	return 0;
}

/*
 * Before packet 1: discard any inherited TPG FIFO content with the same
 * TPG-local clear as dsi_ctrl_hw_cmn_reset_cmd_fifo(), and W1C the sticky
 * overflow latches as dsi_ctrl_hw_cmn_mask_error_intr() does. ERR_INT_MASK0
 * is not touched: no interrupt path is used.
 */
static int g0q_pre_tx(struct g0q_off_ctx *ctx)
{
	u32 fifo;

	g0q_wr(ctx, DSI_TPG_CTRL, 0);
	g0q_wr(ctx, DSI_TPG_FIFO_RESET, 1);
	udelay(1);
	g0q_wr(ctx, DSI_TPG_FIFO_RESET, 0);
	g0q_rd(ctx, DSI_TPG_FIFO_STATUS, W_TPG_FIFO_CLEARED);
	g0q_wr(ctx, DSI_FIFO_STATUS, G0Q_FIFO_OVERFLOW);
	fifo = g0q_rd(ctx, DSI_FIFO_STATUS, W_FIFO_CLEARED);
	if (fifo & G0Q_FIFO_ERRORS)
		return g0q_end(ctx, G0Q_ABORT_ERROR, -EIO);
	if ((fifo & G0Q_LANE_FIFOS_EMPTY) != G0Q_LANE_FIFOS_EMPTY)
		return g0q_end(ctx, G0Q_ABORT_STATE, -EBUSY);
	ctx->words[W_FLAGS] |= G0Q_F_PRE_TX_CLEAN;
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
	if (n == 0 && g0q_pre_tx(ctx))
		return ctx->rc;

	/* W1C a stale DMA_DONE only, then arm DONE with the known enables. */
	armed = ctx->saved_int_en | G0Q_DMA_DONE_EN;
	g0q_wr(ctx, DSI_INT_CTRL, ctx->saved_int_en | G0Q_DMA_DONE);
	g0q_wr(ctx, DSI_INT_CTRL, armed);
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_PKT + 3 * n);
	if ((intr & G0Q_INT_ENABLE) != armed || (intr & G0Q_DMA_DONE) ||
	    (intr & G0Q_INT_STATUS & ~G0Q_DMA_DONE) != ctx->admitted_latches)
		return g0q_end(ctx, G0Q_ABORT_STATE, -EBUSY);

	/* dsi_ctrl_hw_cmn_kickoff_fifo_command() order. */
	g0q_wr(ctx, DSI_TPG_CTRL, G0Q_TPG_FIFO_MODE);
	g0q_wr(ctx, DSI_TPG_DMA_INIT, w0);
	g0q_wr(ctx, DSI_TPG_DMA_INIT, w1);
	g0q_wr(ctx, DSI_DMA_CTRL, (ctx->saved_dma_ctrl & ~G0Q_DMA_CTRL_CLEAR) | G0Q_DMA_EMBEDDED);
	g0q_wr(ctx, DSI_DMA_LEN, g0q_packets[n].len);
	wmb();
	ctx->words[W_FLAGS] |= G0Q_F_TRIGGERED(n);
	g0q_wr(ctx, DSI_SW_TRIGGER, 1);
	/* dsi_ctrl_hw_cmn_reset_cmd_fifo(), right after kickoff as dsi_ctrl.c 1530:
	 * TPG-FIFO-local, not the controller reset. */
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
	if ((intr & G0Q_INT_STATUS) != ctx->admitted_latches)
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
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_FINAL_INT_PRE);
	if (g0q_sample_errors(ctx, intr, fifo, status) || (status & GENMASK(4, 0)) ||
	    (intr & G0Q_INT_STATUS) != ctx->admitted_latches) {
		g0q_end(ctx, G0Q_ABORT_FINAL, -EIO);
		return;
	}
	/* Leave the sticky overflow latches clear as the vendor unmask does. */
	g0q_wr(ctx, DSI_FIFO_STATUS, G0Q_FIFO_OVERFLOW);
	g0q_rd(ctx, DSI_FIFO_STATUS, W_FINAL_FIFO_CLEARED);
	ctx->words[W_FLAGS] |= G0Q_F_FINAL_OVERFLOW_CLEARED;
	g0q_wr(ctx, DSI_DMA_CTRL, ctx->saved_dma_ctrl);
	g0q_wr(ctx, DSI_DMA_LEN, ctx->saved_dma_len);
	g0q_wr(ctx, DSI_INT_CTRL, ctx->saved_int_en);
	ctx->words[W_FLAGS] |= G0Q_F_RESTORED;
	intr = g0q_rd(ctx, DSI_INT_CTRL, W_FINAL_INT);
	if ((intr & G0Q_INT_ENABLE) != ctx->saved_int_en) {
		/* Restore written but not read back: keep custody. */
		g0q_end(ctx, G0Q_ABORT_FINAL, -EIO);
		return;
	}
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
		/*
		 * The sequencer's own predicate or link check refused before TX.
		 * Before TX the only possible writes are the claim's INTF1 drain
		 * writes: after one, this is a changed-state abort (zero packets,
		 * no restore, address custody kept); without one, a plain skip.
		 */
		if (ctx->words[W_FLAGS] & G0Q_F_ANY_WRITE) {
			g0q_drain_fail(ctx, G0Q_DF_LINK, 0, (u32)ret, 0);
			g0q_end(ctx, G0Q_ABORT_DRAIN, ret);
		} else {
			g0q_release_regions(ctx);
			g0q_end(ctx, G0Q_SKIP_LINK, ret);
		}
	}
out:
	ctx->env->finish(ctx);
	return ctx->outcome;
}

/* One fixed-width line: outcome, stage, rc, started, completed, raw words. */
static int g0q_off_format(const struct g0q_off_ctx *ctx, char *buf)
{
	int n, i;

	n = sysfs_emit(buf, "PANELOFF3 %s %u %d %u %u",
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

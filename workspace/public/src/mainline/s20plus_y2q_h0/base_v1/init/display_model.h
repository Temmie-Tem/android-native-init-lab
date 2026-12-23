// SPDX-License-Identifier: GPL-2.0-only
/* Guest-only controller model. Neither a DT switch nor a user command can
 * substitute it for the board backend. Unsupported bus accesses fail QA. */
static u32 sim_te = 0x180044, sim_ar = 0x80000002, sim_frame = 100;
static u32 regs[0xb60/4], words[8], used, transfers;
static bool mapped, gated, mmcx;

static bool map_panel(void)
{
	if (!mapped) {
		mapped = true;
		mmcx = !fault("lab,panel-no-vote") && !fault("lab,panel-pstate") && !fault("lab,panel-hold-failed");
		if (fault("lab,panel-observed") || fault("lab,panel-ccf") ||
		    fault("lab,panel-attach") || fault("lab,panel-late"))
			mmcx = false;
		clocks_held = mmcx;
		regs[0] = 0x20040000;
		regs[1] = 0x1f5;
		regs[0x5c/4] = 3200 << 16;
		regs[0xa8/4] = 0x1f1f;
		regs[0x11c/4] = 0x23f;
		regs[0x84/4] = 0x80000004;
		regs[MODE/4] = 0x14000000;
		regs[INTR/4] = 1;
		regs[0xab0/4] = regs[0x43c/4] = 1;
		if (fault("lab,panel-idle")) sim_ar = 0;
	}
	return true;
}
static bool mmcx_live(void) { return mmcx; }

static bool hold_mmcx(void)
{
	if (fault("lab,panel-attach"))
		schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
	if (fault("lab,panel-late"))
		msleep(2500);
	mmcx = !fault("lab,panel-hold-failed") && !fault("lab,panel-pstate");
	return mmcx;
}

static bool hold_display_clocks(void)
{
	if (fault("lab,panel-ccf"))
		return false;
	clocks_held = true;
	return true;
}

static u32 hw_read(enum pbank b, unsigned int r)
{
	bool moving = (sim_ar & BIT(31)) || fault("lab,panel-drain");

	if (b == GCC_BANK) {
		gated = false;
		if (fault("lab,panel-clocks") && (r == 0xb034 || r == 0xb038))
			return 0x80004220;
		if (r == 0xb00c && fault("lab,panel-ahb"))
			return 0x80000000;
		if (r == 0xb038 && fault("lab,panel-gcc-read"))
			return ~0U;
		if (r == 0xb044 && (!clocks_held || fault("lab,panel-xo-loss")))
			return 0x80000000;
		if (r == 0xb038)
			return 0x80004220;
		if (r == 0xb034)
			return 0x4221;
		return r == 0xb020 ? 0x80000002 : 1;
	}
	if (!mmcx || !clocks_held || fault("lab,panel-clocks") || fault("lab,panel-xo-loss") ||
	    fault("lab,panel-ahb") || fault("lab,panel-gcc-read") || gated)
		pr_err("H0_ERROR unsafe bus read\n");
	if (b == CC_BANK && fault("lab,panel-spin")) {
		pr_info("Y2Q simulated unresponsive cpu=%d\n", raw_smp_processor_id());
		local_irq_disable();
		for (;;)
			asm volatile("wfi");
	}
	if (b == CC_BANK) {
		if (r == 0x3000) {
			gated = fault("lab,panel-gdsc");
			return gated ? 1 : 0xf822f000;
		}
		if (r == 0x2000) return 0;
		gated = (r == 0x605c && fault("lab,panel-xo")) || (r == 0x2028 && (fault("lab,panel-byte") ||
			(fault("lab,panel-loss") && !(sim_ar & BIT(31)))));
		return gated ? 0x80000000 : 1;
	}
	if (b == CTL_BANK)
		return r == 0xf4 ? 2 : r == 0x64 ? 1 : (r == 0x2f4 && fault("lab,panel-dual") ? 4 : 0);
	if (b == INTF_BANK) {
		if (r == AR) return sim_ar;
		if (r == TE) return sim_te;
		if (r == LINE) return moving ? 500 + sim_frame % 2000 : 3200;
		if (r == FRAME) return moving ? ++sim_frame : sim_frame;
		return 0;
	}
	if (r == STATUS) return fault("lab,panel-busy") ? 2 : moving ? 5 : 0;
	if (r == FIFO) return moving ? 0x1310 : 0x11111010;
	return regs[r/4];
}

static void hw_write(enum pbank b, unsigned int r, u32 v)
{
	if (!spent || gated || !mmcx)
		pr_err("H0_ERROR unexpected write\n");
	if (b == INTF_BANK && r == TE && sim_te == 0x180044 && v == 0x80044)
		sim_te = v;
	else if (b == INTF_BANK && r == AR && sim_te == 0x80044 && v == 2) {
		if (!fault("lab,panel-ar")) sim_ar = v;
	} else if (b != DSI_BANK || (sim_ar & BIT(31)))
		pr_err("H0_ERROR write outside drained DSI\n");
	else if (r == INTR)
		regs[r/4] = (regs[r/4] & P_IRQS & ~v) | (v & (P_IRQS << 1)) |
			    fault("lab,panel-stale");
	else if (r == CLEAR) {
		if (v) used = 0;
		regs[r/4] = v;
	} else if (r == PUSH && used < ARRAY_SIZE(words))
		words[used++] = v;
	else if (r == TRIGGER) {
		if (transfers >= 3 || v != 1 || regs[TPG/4] != 0x30006 ||
		    regs[MODE/4] != BIT(28) || !(regs[INTR/4] & 2) || regs[INTR/4] & 1 ||
		    used != ALIGN(regs[LENGTH/4], 8)/4 || regs[LENGTH/4] != groups[transfers].size ||
		    memcmp(words, groups[transfers].words, used*4))
			pr_err("H0_ERROR packet\n");
		pr_info("Y2Q fifo bytes=%u words=%*phN\n", regs[LENGTH/4], used*4, words);
		if (!fault("lab,panel-timeout")) regs[INTR/4] |= 1;
		if (fault("lab,panel-error") && transfers == 1) regs[INTR/4] |= BIT(24);
		transfers++;
	} else if (r == TPG || r == MODE || r == LENGTH)
		regs[r/4] = v;
	else
		pr_err("H0_ERROR unexpected register\n");
}

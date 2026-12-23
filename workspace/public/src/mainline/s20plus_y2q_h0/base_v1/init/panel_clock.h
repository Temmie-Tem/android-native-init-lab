// SPDX-License-Identifier: GPL-2.0-only
#include <dt-bindings/clock/qcom,gcc-sm8250.h>
#include <linux/clk-provider.h>

/* Board only. Keep the firmware scanout path. Never restart a halted
 * fetch master. Kona marks the separate GCC XO branch critical. */
static bool retain_branch(unsigned int index, u32 off)
{
	struct of_phandle_args spec = {
		.np = gcc_node, .args_count = 1, .args = { index },
	};
	struct clk *clk;
	u32 old;

	if (!panel_safe())
		return false;
	old = prd(GCC_BANK, off);
	if ((index == GCC_DISP_HF_AXI_CLK && (old & 0x80000001) != 1) ||
	    (index == GCC_DISP_XO_CLK && old != 0x80000000 && (old & 0x80000001) != 1))
		return false;
	clk = of_clk_get_from_provider(&spec);
	if (IS_ERR_OR_NULL(clk))
		return false;
	/* Boot-long reference. No rate, parent, PLL or reset programming.
	 * No retry or release of a possibly acquired vote under live scanout. */
	return panel_safe() && !clk_prepare_enable(clk) && panel_safe() &&
	       __clk_is_enabled(clk) && (prd(GCC_BANK, off) & 0x80000001) == 1;
}

static bool hold_display_clocks(void)
{
	return retain_branch(GCC_DISP_HF_AXI_CLK, 0xb034) &&
	       retain_branch(GCC_DISP_XO_CLK, 0xb044);
}

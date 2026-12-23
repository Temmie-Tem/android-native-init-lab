// SPDX-License-Identifier: GPL-2.0
/* CCF model only. No simulated clocks or substitutions on the phone. */
struct mock_gate {
	struct clk_hw hw;
	bool live;
};
static struct mock_gate mocks[4];
static unsigned int dropped;
static u64 trigger;
static bool flat, reverse, persistent;

static int mock_enable(struct clk_hw *hw)
{
	if (reverse && dropped == 2 && hw == &mocks[2].hw)
		return -EIO;
	container_of(hw, struct mock_gate, hw)->live = true;
	if (!persistent)
		trigger = 0;
	return 0;
}

static void mock_disable(struct clk_hw *hw)
{
	container_of(hw, struct mock_gate, hw)->live = false;
	if (++dropped == 2 && !flat)
		trigger = ktime_get_ns() + 15 * NSEC_PER_MSEC;
}

static int mock_live(struct clk_hw *hw)
{
	return container_of(hw, struct mock_gate, hw)->live;
}

static const struct clk_ops mock_ops = {
	.enable = mock_enable, .disable = mock_disable, .is_enabled = mock_live,
};

static unsigned int __init model_speed(void)
{
	return trigger && ktime_get_ns() >= trigger ? 220 : 7500;
}

static void __init gate_model(void)
{
	static const char *const names[] = {
		"gcc_disp_xo_clk", "gcc_disp_sf_axi_clk",
		"gcc_disp_hf_axi_clk", "gcc_gpu_memnoc_gfx_clk",
	};
	unsigned int i;

	flat = of_property_read_bool(of_root, "lab,settle-flat");
	reverse = of_property_read_bool(of_root, "lab,settle-reverse");
	persistent = of_property_read_bool(of_root, "lab,settle-persistent");
	for (i = 0; i < ARRAY_SIZE(mocks); i++) {
		const struct clk_init_data init = { .name = names[i], .ops = &mock_ops };

		mocks[i].live = true;
		mocks[i].hw.init = &init;
		WARN_ON(clk_hw_register(NULL, &mocks[i].hw));
	}
}

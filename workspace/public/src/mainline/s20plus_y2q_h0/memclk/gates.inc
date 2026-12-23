// SPDX-License-Identifier: GPL-2.0
/* Included by clk.c. The walk already holds prepare_lock and provider PM
 * references. Never time memory or prepare a clock with enable_lock held. */
#include <linux/y2q-ladder.h>

static bool tried __initdata;
static unsigned int nr_gates __initdata;

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
/* Real CCF tree, synthetic state and deterministic detector inputs. */
static struct clk_hw test_gate;
static bool test_on = true, test_fail, test_flat, test_fixed;

static int gate_test_enable(struct clk_hw *hw)
{
	if (test_fail)
		return -EIO;
	test_on = true;
	return 0;
}

static void gate_test_disable(struct clk_hw *hw)
{
	test_on = false;
}

static int gate_test_live(struct clk_hw *hw)
{
	return test_on;
}

static const struct clk_ops gate_test_ops = {
	.enable = gate_test_enable, .disable = gate_test_disable, .is_enabled = gate_test_live,
};

static void __init gate_model(void)
{
	const struct clk_init_data init = { .name = "lab_gate", .ops = &gate_test_ops };

	test_fail = of_property_read_bool(of_root, "lab,gate-fail");
	test_flat = of_property_read_bool(of_root, "lab,gate-flat");
	test_fixed = of_property_read_bool(of_root, "lab,gate-fixed");
	test_gate.init = &init;
	WARN_ON(clk_hw_register(NULL, &test_gate));
	if (of_property_read_bool(of_root, "lab,gate-parent"))
		WARN_ON(IS_ERR(clk_hw_register_fixed_factor_parent_hw(NULL, "lab_child",
			&test_gate, CLK_OPS_PARENT_ENABLE, 1, 1)));
}
#endif

static unsigned int __init gate_speed(struct clk_core *core)
{
	unsigned int speed = ladder_speed();

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	if (core->hw == &test_gate && speed)
		return test_flat || (test_on && !(tried && test_fixed)) ? 7000 : 220;
#endif
	return speed;
}

static void __init gate_done(struct clk_core *core, const char *op, int on,
			     unsigned int before, unsigned int cpu)
{
	unsigned int after = gate_speed(core), repeat = 0, recovered;
	unsigned long flags;
	int ret;

	if (!tried && before >= 1000 && after && after < before / 4)
		repeat = gate_speed(core);
	pr_info("Y2Q_GATE n=%u name=%s op=%s on=%d cpu=%u/%u pre=%u post=%u repeat=%u MB_s\n",
		++nr_gates, core->name, op, on, cpu, raw_smp_processor_id(), before, after, repeat);
	if (!repeat || repeat >= before / 4 || cpu != raw_smp_processor_id())
		return;

	/* One attempt, through the normal parent and provider chain. Retain
	 * the reference so the ongoing walk cannot undo the restoration. */
	tried = true;
	pr_info("Y2Q_RESTORE begin name=%s\n", core->name);
	ret = clk_core_prepare_enable(core);
	flags = clk_enable_lock();
	on = clk_core_is_enabled(core);
	clk_enable_unlock(flags);
	recovered = gate_speed(core);
	pr_info("Y2Q_RESTORE end name=%s rc=%d on=%d cpu=%u MB_s=%u again=%u\n",
		core->name, ret, on, raw_smp_processor_id(), recovered, gate_speed(core));
}

/* SDCC2's RCG temporarily gets its parent even with no gate ops of its
 * own. On this GCC the chain can drop one real disable (a fixed PLL,
 * possibly behind a divider) and then one unprepare (RPMh XO). Reproduce
 * clk_core_disable_unprepare's two calls, sampling only outside the spin
 * lock. A successful restore takes its own reference before our put. */
static void __init gate_parent_put(struct clk_core *child)
{
	struct clk_core *parent = child->parent, *p, *gate = NULL;
	unsigned long flags;
	unsigned int cpu = raw_smp_processor_id(), pre = gate_speed(parent);
	int on = 0;

	flags = clk_enable_lock();
	for (p = parent; p && p->enable_count == 1 && !(p->flags & CLK_IS_CRITICAL); p = p->parent)
		if (p->ops->disable) {
			gate = p;
			break;
		}
	clk_core_disable(parent);
	if (gate)
		on = clk_core_is_enabled(gate);
	clk_enable_unlock(flags);
	pr_info("Y2Q_PARENT child=%s parent=%s drop=%s\n", child->name, parent->name,
		gate ? gate->name : "none");
	if (gate)
		gate_done(gate, "parent-disable", on, pre, cpu);

	gate = NULL;
	for (p = parent; p && p->prepare_count == 1 && !(p->flags & CLK_IS_CRITICAL); p = p->parent)
		if (p->ops->unprepare) {
			gate = p;
			break;
		}
	if (gate)
		pre = gate_speed(gate);
	clk_core_unprepare_lock(parent);
	if (gate)
		gate_done(gate, "parent-unprepare", clk_core_is_prepared(gate), pre, cpu);
}

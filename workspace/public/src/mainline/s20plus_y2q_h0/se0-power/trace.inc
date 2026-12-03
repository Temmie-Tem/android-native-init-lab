/* Passive RAM receipts for the one RSC and its direct RPMhPD child. */
static unsigned int rsc_stage, child_added, pd_stage;

bool y2q_rsc_target(const struct device_node *node)
{
	return se0_named(node, "rsc@18200000") && se0_named(node->parent, "soc@0") &&
		node->parent->parent == of_root && of_machine_is_compatible("samsung,y2q");
}

bool y2q_pd_target(const struct device_node *node)
{
	return se0_named(node, "power-controller") && y2q_rsc_target(node->parent);
}

void y2q_rsc_mark(const struct device_node *node, unsigned int phase, int rc)
{
	if (y2q_rsc_target(node))
		WRITE_ONCE(rsc_stage, se0_pack(phase, 0, rc));
}

void y2q_pd_added(const struct device_node *node, int rc)
{
	unsigned int previous;
	if (!y2q_pd_target(node))
		return;
	previous = READ_ONCE(child_added);
	while (previous != se0_pack(1, 0, 0) &&
	       !try_cmpxchg(&child_added, &previous, se0_pack(1, 0, rc)))
		cpu_relax();
}

void y2q_pd_mark(const struct device_node *node, unsigned int phase, int rc)
{
	if (y2q_pd_target(node))
		WRITE_ONCE(pd_stage, se0_pack(phase, 0, rc));
}

module_param_cb(se0_rsc, &se0_bind_ops, &rsc_stage, 0444);
module_param_cb(se0_pd_added, &se0_bind_ops, &child_added, 0444);
module_param_cb(se0_pd, &se0_bind_ops, &pd_stage, 0444);

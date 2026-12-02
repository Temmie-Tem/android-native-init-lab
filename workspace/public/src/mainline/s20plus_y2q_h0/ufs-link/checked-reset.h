// SPDX-License-Identifier: GPL-2.0-only
/* Included only by the H0 reset candidate. BCR reports the endpoint reset
 * request. It is not a bus drain or a reason to release DMA mappings. */
#include <linux/of_address.h>
#include <linux/regmap.h>
#include <linux/reset.h>
#include <dt-bindings/clock/qcom,gcc-sm8250.h>

#define Y2Q_UFS_PHY_BCR 0x77000

struct y2q_reset {
	struct platform_device *provider;
	struct reset_control *line;
	struct regmap *map;
};

static bool y2q_reset_acquire(struct device *dev, struct y2q_reset *reset)
{
	struct of_phandle_args args;
	struct resource res;
	unsigned int value;
	int match = of_property_match_string(dev->of_node, "reset-names", "rst");

	if (match < 0 || of_parse_phandle_with_args(dev->of_node, "resets",
						"#reset-cells", match, &args))
		return false;
	if (args.args_count == 1 && args.args[0] == GCC_UFS_PHY_BCR &&
	    of_device_is_compatible(args.np, "qcom,gcc-sm8250") &&
	    !of_address_to_resource(args.np, 0, &res) && res.start == 0x100000 &&
	    resource_size(&res) >= Y2Q_UFS_PHY_BCR + sizeof(u32))
		reset->provider = of_find_device_by_node(args.np);
	of_node_put(args.np);
	if (!reset->provider)
		return false;
	reset->line = devm_reset_control_get_exclusive(dev, "rst");
	reset->map = dev_get_regmap(&reset->provider->dev, NULL);
	return !IS_ERR_OR_NULL(reset->line) && reset->map &&
	       !regmap_read(reset->map, Y2Q_UFS_PHY_BCR, &value) && !(value & 1);
}

static void y2q_assert_stuck_reset(struct device *dev, struct y2q_owned *t,
				   struct iommu_domain *domain, struct y2q_reset *reset)
{
	unsigned int before, after;
	int requested, observed;

	if (!t->stuck_hce || iommu_get_domain_for_dev(dev) != domain ||
	    !owned_version(t) || !swap_controls(&t->hci, 0, true) ||
	    !owned_no_foreign_work(&t->hci) ||
	    regmap_read(reset->map, Y2Q_UFS_PHY_BCR, &before) || (before & 1))
		return;
	requested = reset_control_assert(reset->line);
	observed = regmap_read(reset->map, Y2Q_UFS_PHY_BCR, &after);
	dev_err(dev, "UFS stop unproved: reset request rc=%d read rc=%d asserted=%d; DMA pinned\n",
		requested, observed, observed ? -1 : (int)(after & 1));
}

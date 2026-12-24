// SPDX-License-Identifier: GPL-2.0-only
/* No DISPCC driver, no assumption about firmware's RPMh vote. The first
 * read on the board always stops at or before this boundary. Only a separate
 * request can acquire the domain named by the unchanged clock-controller DT. */
#include <dt-bindings/power/qcom,rpmhpd.h>
static struct device *supply;

static bool mmcx_live(void)
{
	/* genpd_runtime_resume() ignores a performance restore error. */
	return supply && supply->pm_domain && pm_runtime_enabled(supply) &&
	       pm_runtime_active(supply) && dev_gpd_data(supply) &&
	       READ_ONCE(dev_gpd_data(supply)->performance_state) == RPMH_REGULATOR_LEVEL_NOM &&
	       atomic_read(&supply->power.usage_count) > 0;
}

static bool hold_mmcx(void)
{
	struct of_phandle_args spec;
	struct device_node *np;
	struct platform_device *pdev;
	struct device *v;
	struct resource res;
	bool ok;

	np = of_find_compatible_node(NULL, NULL, "qcom,sm8250-dispcc");
	if (!np)
		return false;
	ok = of_device_is_available(np) && !of_address_to_resource(np, 0, &res) &&
	     res.start == banks[CC_BANK].start && resource_size(&res) == banks[CC_BANK].len &&
	     of_count_phandle_with_args(np, "power-domains", "#power-domain-cells") == 1 &&
	     !of_parse_phandle_with_args(np, "power-domains", "#power-domain-cells", 0, &spec);
	if (ok) {
		ok = spec.args_count == 1 && spec.args[0] == RPMHPD_MMCX &&
		     of_device_is_compatible(spec.np, "qcom,sm8250-rpmhpd");
		of_node_put(spec.np);
	}
	pdev = ok ? of_find_device_by_node(np) : NULL;
	of_node_put(np);
	if (!pdev || !device_trylock(&pdev->dev))
		return false;
	v = pdev->dev.driver || !panel_safe() ? NULL : dev_pm_domain_attach_by_id(&pdev->dev, 0);
	device_unlock(&pdev->dev);
	/* One attempt. Do not drop a partial vote under inherited scanout. */
	if (IS_ERR_OR_NULL(v) || !panel_safe() ||
	    dev_pm_genpd_set_performance_state(v, RPMH_REGULATOR_LEVEL_NOM) ||
	    !panel_safe() || pm_runtime_resume_and_get(v) < 0)
		return false;
	supply = v;
	return mmcx_live();
}

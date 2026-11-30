// SPDX-License-Identifier: GPL-2.0
#include <linux/completion.h>
#include <linux/device/bus.h>
#include <linux/jiffies.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

struct gate_wait {
	struct notifier_block notifier;
	struct completion bound;
	struct device_node *node;
};

static int gate_bound(struct notifier_block *notifier, unsigned long event, void *data)
{
	struct gate_wait *wait = container_of(notifier, struct gate_wait, notifier);
	struct device *dev = data;

	if (event == BUS_NOTIFY_BOUND_DRIVER && dev->of_node == wait->node &&
	    !strcmp(dev->driver->name, "reg-fixed-voltage"))
		complete(&wait->bound);
	return NOTIFY_DONE;
}

static int __init enable_wlan_gate(void)
{
	struct gate_wait wait = { .notifier.notifier_call = gate_bound };
	struct of_changeset change;
	const char *status;
	int ret;

	if (!of_machine_is_compatible("samsung,g0q"))
		return -ENODEV;
	wait.node = of_find_node_by_path("/wifi-lab-enable");
	if (!wait.node)
		return -ENODEV;
	ret = of_property_read_string(wait.node, "status", &status);
	if (ret || strcmp(status, "disabled") ||
	    !of_device_is_compatible(wait.node, "regulator-fixed")) {
		ret = -EINVAL;
		goto put;
	}

	init_completion(&wait.bound);
	ret = bus_register_notifier(&platform_bus_type, &wait.notifier);
	if (ret)
		goto put;
	of_changeset_init(&change);
	ret = of_changeset_update_prop_string(&change, wait.node, "status", "okay");
	if (!ret)
		ret = of_changeset_apply(&change);
	if (!ret && !wait_for_completion_timeout(&wait.bound, msecs_to_jiffies(5000)))
		ret = -ETIMEDOUT;
	bus_unregister_notifier(&platform_bus_type, &wait.notifier);
	of_changeset_destroy(&change);
	pr_info("g0q WLAN regulator bind rc=%d\n", ret);
put:
	of_node_put(wait.node);
	return ret;
}

module_init(enable_wlan_gate);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Post-arm g0q WLAN regulator activation for host experiments");

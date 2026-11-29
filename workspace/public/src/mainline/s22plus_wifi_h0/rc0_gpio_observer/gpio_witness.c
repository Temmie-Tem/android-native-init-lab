// SPDX-License-Identifier: GPL-2.0
/* H0 observation for the g0q RC0 enumeration study. */
#include <linux/gpio/driver.h>
#include <linux/gpio/consumer.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/spinlock.h>
#include <linux/tracepoint.h>

#define BOARD "samsung,g0q"
#define CONTROLLER "/soc@0/pinctrl@f100000"
#define RC "/soc@0/pcie@1c00000"
#define PORT RC "/pcie@0"
#define CONTROLLER_COMPAT "qcom,sm8450-tlmm"
#define WL_ENABLE 80
#define PERST 94

enum watched_line { ENABLE_LINE, RESET_LINE };
struct gpio_record {
	u64 offset_ns;
	enum watched_line line;
	int raw;
};

static DEFINE_SPINLOCK(record_lock);
static struct gpio_record records[32];
static unsigned int recorded;
static bool overflow;
static u64 armed_at;
static int enable_gpio, reset_gpio;
static struct tracepoint *value_trace;
static struct gpio_device *controller;

static void observe_set(void *unused, unsigned int gpio, int get, int value)
{
	struct gpio_record *r;
	unsigned long flags;

	if (get || (gpio != enable_gpio && gpio != reset_gpio))
		return;

	spin_lock_irqsave(&record_lock, flags);
	if (recorded < ARRAY_SIZE(records)) {
		r = &records[recorded++];
		r->offset_ns = ktime_get_ns() - armed_at;
		r->line = gpio == enable_gpio ? ENABLE_LINE : RESET_LINE;
		r->raw = value;
	} else {
		overflow = true;
	}
	spin_unlock_irqrestore(&record_lock, flags);
}

static int show_records(char *buf, const struct kernel_param *param)
{
	struct gpio_record snapshot[ARRAY_SIZE(records)];
	unsigned long flags;
	unsigned int count, i;
	bool full;
	ssize_t len;

	spin_lock_irqsave(&record_lock, flags);
	count = recorded;
	full = overflow;
	memcpy(snapshot, records, count * sizeof(*records));
	spin_unlock_irqrestore(&record_lock, flags);

	len = sysfs_emit(buf, "gpio_calls=%u overflow=%u\n", count, full);
	for (i = 0; i < count; i++)
		len += sysfs_emit_at(buf, len, "%s raw=%d offset_ns=%llu\n",
				     snapshot[i].line == ENABLE_LINE ? "enable" : "reset",
				     snapshot[i].raw, snapshot[i].offset_ns);
	return len;
}

static const struct kernel_param_ops record_ops = { .get = show_records };
module_param_cb(calls, &record_ops, NULL, 0444);

static void find_trace(struct tracepoint *tp, void *unused)
{
	if (!strcmp(tp->name, "gpio_value"))
		value_trace = tp;
}

static bool matches_line(struct device_node *node, const char *property,
			 struct device_node *gpio, u32 offset, u32 flags)
{
	struct of_phandle_args args;
	bool match;

	if (!node || of_parse_phandle_with_args(node, property, "#gpio-cells", 0, &args))
		return false;
	match = args.np == gpio && args.args_count == 2 &&
		args.args[0] == offset && args.args[1] == flags;
	of_node_put(args.np);
	return match;
}

static int __init arm(void)
{
	struct device_node *gpio, *rc, *port, *gate;
	struct gpio_desc *enable, *reset;
	bool valid;
	int ret;

	if (!of_machine_is_compatible(BOARD))
		return -ENODEV;
	gpio = of_find_node_by_path(CONTROLLER);
	rc = of_find_node_by_path(RC);
	port = of_find_node_by_path(PORT);
	gate = port ? of_parse_phandle(port, "lab,wl-enable-supply", 0) : NULL;
	valid = gpio && rc && port && gate &&
		of_device_is_compatible(gpio, CONTROLLER_COMPAT) &&
		of_device_is_compatible(port, "pciclass,0604") &&
		of_device_is_compatible(gate, "regulator-fixed") &&
		of_property_read_bool(gate, "enable-active-high") &&
		matches_line(gate, "gpio", gpio, WL_ENABLE, 0) &&
		matches_line(rc, "perst-gpios", gpio, PERST, 1);
	if (valid)
		controller = gpio_device_find_by_fwnode(of_fwnode_handle(gpio));
	of_node_put(gate);
	of_node_put(port);
	of_node_put(rc);
	of_node_put(gpio);
	if (!valid || !controller)
		return -ENODEV;

	enable = gpio_device_get_desc(controller, WL_ENABLE);
	reset = gpio_device_get_desc(controller, PERST);
	if (IS_ERR(enable) || IS_ERR(reset)) {
		ret = -ENODEV;
		goto put_controller;
	}
	enable_gpio = desc_to_gpio(enable);
	reset_gpio = desc_to_gpio(reset);
	if (enable_gpio < 0 || reset_gpio < 0 || enable_gpio == reset_gpio) {
		ret = -EINVAL;
		goto put_controller;
	}
	for_each_kernel_tracepoint(find_trace, NULL);
	if (!value_trace) {
		ret = -ENOENT;
		goto put_controller;
	}
	armed_at = ktime_get_ns();
	ret = tracepoint_probe_register(value_trace, (void *)observe_set, NULL);
	if (!ret)
		return 0;
put_controller:
	gpio_device_put(controller);
	return ret;
}

static void __exit disarm(void)
{
	tracepoint_probe_unregister(value_trace, (void *)observe_set, NULL);
	tracepoint_synchronize_unregister();
	gpio_device_put(controller);
}
module_init(arm);
module_exit(disarm);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Passive GPIO output observation for g0q PCIe enumeration");

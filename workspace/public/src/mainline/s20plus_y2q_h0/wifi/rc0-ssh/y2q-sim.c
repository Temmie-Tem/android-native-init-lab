// SPDX-License-Identifier: GPL-2.0-only
/* Virtual kernel only. Model suppliers, never return success from a PHY or RC probe. */
#include <linux/clk-provider.h>
#include <linux/gpio/driver.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/pm_domain.h>
#include <linux/reset-controller.h>

static int bits[2];
static int get_pin(struct gpio_chip *gc, unsigned int n) { return bits[n]; }
static int set_pin(struct gpio_chip *gc, unsigned int n, int value)
{
	pr_info("SIM pin%u=%d\n", n, value);
	bits[n] = value;
	return 0;
}
static int direction(struct gpio_chip *gc, unsigned int n) { return GPIO_LINE_DIRECTION_OUT; }
static int rst(struct reset_controller_dev *dev, unsigned long n) { return 0; }
static const struct reset_control_ops ops = { .assert = rst, .deassert = rst };
static struct reset_controller_dev resets = { .ops = &ops, .nr_resets = 256 };
static struct generic_pm_domain domain = { .name = "sim-gdsc" };
static struct gpio_chip gpio = {
	.label = "sim-gpio", .get = get_pin, .set = set_pin,
	.get_direction = direction, .direction_output = set_pin, .base = -1, .ngpio = 2,
};

static int sim_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct device_node *np = dev->of_node;
	struct clk_hw_onecell_data *data;
	int ret, i;
	const int gates[] = { 4, 22, 46, 49, 51, 52, 53, 54, 55, 71, 73 };

	data = devm_kzalloc(dev, struct_size(data, hws, 80), GFP_KERNEL);
	if (!data)
		return -ENOMEM;
	data->num = 80;
	for (i = 0; i < ARRAY_SIZE(gates); i++) {
		int k = gates[i];
		const char *name = devm_kasprintf(dev, GFP_KERNEL, "sim%d", k);

		if (!name)
			return -ENOMEM;
		data->hws[k] = devm_clk_hw_register_fixed_rate(dev, name, NULL, 0,
					k == 46 ? 100000000 : k == 53 ? 125000000 : 19200000);
		if (IS_ERR(data->hws[k]))
			return PTR_ERR(data->hws[k]);
	}
	ret = devm_of_clk_add_hw_provider(dev, of_clk_hw_onecell_get, data);
	if (ret)
		return ret;
	resets.of_node = np;
	ret = devm_reset_controller_register(dev, &resets);
	if (ret)
		return ret;
	gpio.parent = dev;
	ret = devm_gpiochip_add_data(dev, &gpio, NULL);
	if (ret)
		return ret;
	ret = pm_genpd_init(&domain, NULL, true);
	if (ret)
		return ret;
	return of_genpd_add_provider_simple(np, &domain);
}

static const struct of_device_id sim_ids[] = { { .compatible = "lab,y2q-sim" }, {} };
static struct platform_driver sim_driver = {
	.probe = sim_probe, .driver = { .name = "y2q-sim", .of_match_table = sim_ids },
};
builtin_platform_driver(sim_driver);

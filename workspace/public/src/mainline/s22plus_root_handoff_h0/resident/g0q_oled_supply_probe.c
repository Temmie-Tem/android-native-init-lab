// SPDX-License-Identifier: GPL-2.0-only
/* One FYG8 post-service DISPCC sample. No DPU, DSI or PHY mapping. */
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/pm_runtime.h>
#include "g0q_oled_supply_overlay.h"

#define BANK_NODE "/soc@0/clock-controller@af00000"
#define OBS_NODE "/g0q-oled-supply-observer"
#define GCC_NODE "/soc@0/clock-controller@100000"

static struct {
	unsigned int stage, count;
	int rc;
	u32 words[6];
} sample;

static int snapshot_get(char *buf, const struct kernel_param *unused)
{
	return sysfs_emit(buf, "SUPPLY1 %u %d %u %08x %08x %08x %08x %08x %08x\n",
			  sample.stage, sample.rc, sample.count, sample.words[0],
			  sample.words[1], sample.words[2], sample.words[3],
			  sample.words[4], sample.words[5]);
}
static const struct kernel_param_ops snapshot_ops = { .get = snapshot_get };
module_param_cb(snapshot, &snapshot_ops, NULL, 0400);

static int observe_bank(struct platform_device *pdev)
{
	static const u32 offset[] = { 0x9000, 0x80a4, 0x8028, 0x802c, 0x8004, 0x8038 };
	struct device *dev = &pdev->dev;
	struct device_node *node, *expected;
	struct platform_device *bank, *gcc;
	struct resource *res;
	void __iomem *base;
	int ret = -ENODEV, release_rc;
	unsigned int i;

	if (sample.stage != 2)
		return -EALREADY;
	sample.stage = 3;
	if (!dev->pm_domain || !of_node_name_eq(dev->of_node, "g0q-oled-supply-observer"))
		goto done;
	node = of_parse_phandle(dev->of_node, "samsung,observed-dispcc", 0);
	if (!node)
		goto done;
	expected = of_find_node_by_path(BANK_NODE);
	if (node != expected ||
	    !of_device_is_compatible(node, "qcom,sm8450-dispcc")) {
		of_node_put(expected);
		of_node_put(node);
		goto done;
	}
	of_node_put(expected);
	bank = of_find_device_by_node(node);
	of_node_put(node);
	if (!bank)
		goto done;
	if (!device_trylock(&bank->dev)) {
		ret = -EBUSY;
		goto put_bank;
	}
	if (bank->dev.driver) {
		ret = -EBUSY;
		goto unlock;
	}
	res = platform_get_resource(bank, IORESOURCE_MEM, 0);
	if (!res || res->start != 0x0af00000 || resource_size(res) != 0x20000)
		goto unlock;
	base = devm_ioremap_resource(dev, res);
	if (IS_ERR(base)) {
		ret = PTR_ERR(base);
		goto unlock;
	}
	sample.stage = 4;
	ret = devm_pm_runtime_enable(dev);
	if (ret)
		goto unlock;
	ret = pm_runtime_resume_and_get(dev);
	if (ret < 0)
		goto unlock;
	sample.stage = 5;
	/* The original DISPCC probe accesses this bank after the MMCX resume.
	 * Its input AHB/XO gates are kept on by the bound GCC provider.
	 */
	ret = -ENODEV;
	node = of_find_node_by_path(GCC_NODE);
	if (!node)
		goto put_pm;
	gcc = of_device_is_compatible(node, "qcom,gcc-sm8450") ?
		of_find_device_by_node(node) : NULL;
	of_node_put(node);
	if (!gcc)
		goto put_pm;
	if (device_trylock(&gcc->dev)) {
		if (gcc->dev.driver && !strcmp(gcc->dev.driver->name, "gcc-sm8450")) {
			for (i = 0; i < ARRAY_SIZE(offset); i++) {
				sample.words[i] = readl(base + offset[i]);
				sample.count++;
			}
			sample.stage = 6;
			ret = 0;
		}
		device_unlock(&gcc->dev);
	} else {
		ret = -EBUSY;
	}
	platform_device_put(gcc);
put_pm:
	release_rc = pm_runtime_put_sync(dev);
	if (!ret && release_rc < 0)
		ret = release_rc;
unlock:
	device_unlock(&bank->dev);
put_bank:
	platform_device_put(bank);
done:
	sample.rc = ret;
	return ret;
}

static const struct of_device_id snapshot_ids[] = {
	{ .compatible = "samsung,g0q-fyg8-dispcc-snapshot" }, { }
};
static struct platform_driver observer = {
	.driver = { .name = "g0q-oled-supply-observer", .of_match_table = snapshot_ids },
};

static int __init snapshot_init(void)
{
	struct device_node *existing;
	int id = 0, err;

	if (!of_machine_is_compatible("samsung,g0q") || !of_machine_is_compatible("qcom,sm8450"))
		return -ENODEV;
	existing = of_find_node_by_path(OBS_NODE);
	if (existing) {
		of_node_put(existing);
		return -EEXIST;
	}
	sample.stage = 1;
	sample.rc = of_overlay_fdt_apply(supply_dtbo, sizeof(supply_dtbo), &id, NULL);
	if (!sample.rc) {
		sample.stage = 2;
		sample.rc = -ENODEV;
		/* Synchronous one-shot. The platform core disallows deferred reprobe. */
		err = platform_driver_probe(&observer, observe_bank);
		if (!err)
			platform_driver_unregister(&observer);
		else if (!sample.rc || sample.stage == 2)
			sample.rc = err;
	}
	if (id > 0) {
		err = of_overlay_remove(&id);
		if (err) {
			sample.stage = 7;
			sample.rc = err;
		}
	}
	/* LOAD is not evidence of a read. The coordinator records the actual result. */
	return 0;
}
module_init(snapshot_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("One FYG8 post-service DISPCC status sample");

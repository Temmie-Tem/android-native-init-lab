/* State belongs to this boot. Callback and device-registration order are independent. */
#include <linux/y2q-se0-bind.h>
static const struct device_node *se0_selected;
static unsigned int creation, matching, binding, supplier_class;

static bool se0_named(const struct device_node *node, const char *name)
{
	return node && node->full_name && !strcmp(kbasename(node->full_name), name);
}

void y2q_se0_select(struct device_node *node)
{
	if (se0_named(node, "i2c@980000") && se0_named(node->parent, "geniqup@9c0000") &&
	    se0_named(node->parent->parent, "soc@0") && node->parent->parent->parent == of_root &&
	    of_machine_is_compatible("samsung,y2q"))
		WRITE_ONCE(se0_selected, node);
}

bool y2q_se0_node(const struct device_node *node)
{
	return node && node == READ_ONCE(se0_selected);
}

#define SE0_PENDING 65535
static unsigned int se0_pack(unsigned int phase, unsigned int detail, int result)
{
	unsigned int code = result == SE0_PENDING ? SE0_PENDING :
		result <= 0 && result >= -4095 ? -result : 65534;
	return (phase << 24) | (detail << 16) | code;
}

void y2q_se0_create(unsigned int phase, unsigned int resource, int result)
{
	/* Keep a successful device_add witness through later duplicate OF population. */
	unsigned int previous = READ_ONCE(creation);
	while ((previous >> 24) != 9 &&
	       !try_cmpxchg(&creation, &previous, se0_pack(phase, resource, result)))
		cpu_relax();
}

unsigned int y2q_se0_resource(const struct platform_device *pdev)
{
	if (!pdev->num_resources || resource_type(&pdev->resource[0]) != IORESOURCE_MEM)
		return 0;
	return pdev->resource[0].start == 0x980000 && resource_size(&pdev->resource[0]) == 0x4000 ? 1 : 2;
}

void y2q_se0_match(int result)
{
	WRITE_ONCE(matching, result ? 2 : 1);
}

void y2q_se0_supplier(struct fwnode_handle *supplier)
{
	static const char *const names[] = {
		"pinctrl@f100000", "clock-controller@100000", "power-controller",
		"interconnect-qup-virt", "interconnect@9100000", "interconnect@1500000",
		"interconnect@1700000", "interconnect@163d000", "dma-controller@900000",
		"interrupt-controller@17a00000", "iommu@15000000",
	};
	struct device_node *node = to_of_node(supplier);
	unsigned int depth, i;

	for (depth = 0; node && depth < 4; ++depth, node = node->parent)
		for (i = 0; i < ARRAY_SIZE(names); ++i)
			if (se0_named(node, names[i])) {
				WRITE_ONCE(supplier_class, i + 1);
				return;
			}
	WRITE_ONCE(supplier_class, 255);
}

void y2q_se0_binding(unsigned int phase, int result)
{
	if (phase == 4 && result == SE0_PENDING)
		WRITE_ONCE(supplier_class, 0);
	WRITE_ONCE(binding, se0_pack(phase, phase == 4 && result == -EPROBE_DEFER ?
				     READ_ONCE(supplier_class) : 0, result));
}

static int se0_bind_show(char *buf, const struct kernel_param *param)
{
	return sysfs_emit(buf, "%u\n", READ_ONCE(*(unsigned int *)param->arg));
}
static const struct kernel_param_ops se0_bind_ops = { .get = se0_bind_show };
module_param_cb(se0_creation, &se0_bind_ops, &creation, 0444);
module_param_cb(se0_matching, &se0_bind_ops, &matching, 0444);
module_param_cb(se0_binding, &se0_bind_ops, &binding, 0444);

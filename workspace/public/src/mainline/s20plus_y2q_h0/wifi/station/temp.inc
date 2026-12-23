/* Read-only TM status from the two pinned sm8250 resources. Same validity
 * checks as diagnostics/readers.c. No selector, IRQ or threshold writes. */
#include <linux/of_address.h>

static ssize_t temp_show(struct kobject *k, struct kobj_attribute *attr, char *buf)
{
	struct device_node *node;
	int high = -40001, low = 150001, count = 0;

	for_each_compatible_node(node, NULL, "qcom,sm8250-tsens") {
		struct resource res;
		void __iomem *p;
		u32 sensors;

		if (of_property_read_u32(node, "#qcom,sensors", &sensors) ||
		    (sensors != 16 && sensors != 9) || of_address_to_resource(node, 0, &res) ||
		    resource_size(&res) < 0xe8)
			continue;
		p = ioremap(res.start, 0xe8);
		if (!p)
			continue;
		if (readl(p + 0xe4) & BIT(3)) {
			for (u32 i = 0; i < sensors; i++) {
				u32 raw = readl(p + 0xa0 + 4 * i);
				int mc = sign_extend32(raw, 11) * 100;

				if (!(raw & BIT(21)) || (raw & (BIT(16) | BIT(20))) ||
				    mc < -40000 || mc > 150000)
					continue;
				low = min(low, mc);
				high = max(high, mc);
				count++;
			}
		}
		iounmap(p);
	}
	return count ? sysfs_emit(buf, "sensors=%d min_mC=%d max_mC=%d\n", count, low, high) :
		sysfs_emit(buf, "sensors=0\n");
}
static struct kobj_attribute temp_attr = __ATTR(y2q_temp, 0444, temp_show, NULL);

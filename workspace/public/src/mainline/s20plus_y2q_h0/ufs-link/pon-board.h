// SPDX-License-Identifier: GPL-2.0-only
#include <linux/delay.h>
#include <linux/ioport.h>
#include <linux/of_address.h>
#include <linux/io.h>
#include "y2q-pon-read.h"

#if IS_ENABLED(CONFIG_SPMI) || IS_ENABLED(CONFIG_BLOCK) || IS_ENABLED(CONFIG_SCSI_UFSHCD)
#error "PON preflight requires exclusive AP observer and no storage stack"
#endif
static DEFINE_MUTEX(y2q_pon_lock);
static bool y2q_pon_consumed;
static struct y2q_pon_image y2q_pon_snapshot;
static int y2q_pon_error = -ENODATA;

static bool y2q_pon_region(struct device_node *np, const char *name,
			   phys_addr_t base, resource_size_t size)
{
	struct resource res;
	int index = of_property_match_string(np, "reg-names", name);

	return index >= 0 && !of_address_to_resource(np, index, &res) &&
	       res.start == base && resource_size(&res) == size;
}

static int y2q_pon_attempt(void)
{
	void __iomem *core = NULL, *owners = NULL, *obs;
	struct device_node *np, *pm, *pon;
	phys_addr_t channel;
	u32 ee, reg[2];
	int apid, rc = -ENODEV;

	if (!of_machine_is_compatible("samsung,y2q"))
		return rc;
	np = of_find_node_by_path("/soc@0/spmi@c440000");
	if (!np)
		return rc;
	pm = of_find_node_by_path("/soc@0/spmi@c440000/pmic@0");
	pon = of_find_node_by_path("/soc@0/spmi@c440000/pmic@0/pon@800");
	if (!pm || !pon || pm->parent != np || pon->parent != pm ||
	    !of_device_is_available(pm) || !of_device_is_available(pon) ||
	    !of_device_is_available(np) || !of_device_is_compatible(np, "qcom,spmi-pmic-arb") ||
	    of_property_read_u32(np, "qcom,ee", &ee) || ee ||
	    !of_device_is_compatible(pm, "qcom,pm8150") ||
	    of_property_read_u32_array(pm, "reg", reg, 2) || reg[0] || reg[1] ||
	    !of_device_is_compatible(pon, "qcom,pm8998-pon") ||
	    of_property_read_u32(pon, "reg", reg) || reg[0] != 0x800 ||
	    !y2q_pon_region(np, "core", 0xc440000, 0x1100) ||
	    !y2q_pon_region(np, "cnfg", 0xc40a000, 0x26000) ||
	    !y2q_pon_region(np, "obsrvr", 0xe600000, 0x100000))
		goto out;
	core = ioremap(0xc440000, 0x1100);
	owners = ioremap(0xc40a700, 0x800);
	if (!core || !owners)
		goto out;
	apid = y2q_pon_apid(core, owners);
	if (apid < 0)
		goto out;
	channel = 0xe600000 + apid * 0x80;
	if (!request_mem_region(channel, 0x20, "y2q-pon-observer")) {
		rc = -EBUSY;
		goto out;
	}
	obs = ioremap(channel, 0x20);
	if (obs) {
		rc = y2q_pon_sample(obs, &y2q_pon_snapshot);
		iounmap(obs);
	}
	release_mem_region(channel, 0x20);
out:
	if (owners)
		iounmap(owners);
	if (core)
		iounmap(core);
	of_node_put(pon);
	of_node_put(pm);
	of_node_put(np);
	return rc;
}

static ssize_t y2q_link_store(struct kobject *k, struct kobj_attribute *attr,
			      const char *buf, size_t count)
{
	if (task_pid_nr(current) != 1 || count != 6 || memcmp(buf, "start\n", 6))
		return -EINVAL;
	mutex_lock(&y2q_pon_lock);
	if (y2q_pon_consumed) {
		mutex_unlock(&y2q_pon_lock);
		return -EALREADY;
	}
	y2q_pon_consumed = true;
	y2q_pon_error = y2q_pon_attempt();
	mutex_unlock(&y2q_pon_lock);
	return count;
}

static ssize_t y2q_link_show(struct kobject *k, struct kobj_attribute *attr, char *buf)
{
	struct y2q_pon_image *s = &y2q_pon_snapshot;
	ssize_t n;

	mutex_lock(&y2q_pon_lock);
	if (y2q_pon_error)
		n = sysfs_emit(buf, "pon-unavailable %d\n", y2q_pon_error);
	else
		n = sysfs_emit(buf, "pon-v1 %02x %02x %12phN %5phN\n", s->revision,
			       s->subtype, s->key, s->reason);
	mutex_unlock(&y2q_pon_lock);
	return n;
}
static struct kobj_attribute y2q_link_attr = __ATTR(y2q_link, 0600, y2q_link_show, y2q_link_store);

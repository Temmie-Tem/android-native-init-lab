// SPDX-License-Identifier: GPL-2.0-only
/* Included by the H0 board build in qcom-pon.c. Nothing in probe arms a reboot. */
bool y2q_reason_verified;
static atomic_t y2q_reason_attempted = ATOMIC_INIT(0);

static ssize_t y2q_download_store(struct device *dev, struct device_attribute *attr,
				  const char *buf, size_t count)
{
	struct qcom_pon *pon = dev_get_drvdata(dev);
	struct device_node *expected;
	unsigned int rev, subtype, old, check;
	int ret;

	/* Any thread of the global init process. */
	if (task_tgid_nr(current) != 1 || count != 9 || memcmp(buf, "download\n", 9))
		return -EINVAL;
	if (!pon || !of_machine_is_compatible("samsung,y2q") ||
	    !of_device_is_compatible(dev->of_node, "qcom,pm8998-pon") ||
	    !of_node_name_eq(dev->of_node, "pon") ||
	    pon->baseaddr != 0x800 || pon->reason_shift != GEN2_REASON_SHIFT)
		return -ENODEV;
	expected = of_find_node_by_path("/soc@0/spmi@c440000/pmic@0/pon@800");
	if (dev->of_node != expected) {
		of_node_put(expected);
		return -ENODEV;
	}
	of_node_put(expected);
	if (atomic_xchg(&y2q_reason_attempted, 1))
		return -EALREADY;
	ret = regmap_read(pon->regmap, pon->baseaddr + 1, &rev);
	if (ret)
		return ret;
	ret = regmap_read(pon->regmap, pon->baseaddr + 5, &subtype);
	if (ret || rev != 1 || subtype != 4)
		return ret ?: -ENODEV;
	ret = regmap_read(pon->regmap, pon->baseaddr + PON_SOFT_RB_SPARE, &old);
	if (ret)
		return ret;
	/* A pre-existing Download reason cannot witness this request. */
	if ((old & 0xfe) == 0x2a)
		return -EALREADY;
	ret = qcom_pon_reboot_mode_write(&pon->reboot_mode, 0x15);
	if (ret)
		return ret;
	ret = regmap_read(pon->regmap, pon->baseaddr + PON_SOFT_RB_SPARE, &check);
	if (ret || check != ((old & 1) | 0x2a))
		return ret ?: -EIO;
	smp_store_release(&y2q_reason_verified, true);
	return count;
}
static DEVICE_ATTR_WO(y2q_download);

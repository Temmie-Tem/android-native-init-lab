
// SPDX-License-Identifier: GPL-2.0-only
/* Appended to drivers/interconnect/core.c to use its existing named-path
 * API and take a coherent, read-only snapshot under icc_bw_lock. */
#include <linux/io.h>
#include <linux/ioport.h>
#include <linux/workqueue.h>
#include <dt-bindings/interconnect/qcom,icc.h>
#include <dt-bindings/interconnect/qcom,sm8450.h>

static const struct {
	const char *name;
	u32 llcc, ddr;
} s3_levels[] = {
	{ "off", 0, 0 },
	{ "medium", S3_LLCC_MEDIUM, S3_DDR_MEDIUM },
	{ "max", S3_LLCC_MAX, S3_DDR_MAX },
};
static DEFINE_MUTEX(s3_lock);
static struct icc_path *s3_llcc, *s3_ddr;
static struct device *s3_dev;
static unsigned long s3_deadline;
static int s3_level;
static bool s3_virtual;

/* Only for QEMU virt. Exercise real path lookup, aggregation and withdrawal
 * with no MMIO or firmware calls. A separate DDR client survives "off". */
static int s3_noop(struct icc_node *src, struct icc_node *dst)
{
	return 0;
}

static int s3_zero(struct icc_node *n, u32 *avg, u32 *peak)
{
	*avg = *peak = 0;
	return 0;
}

static int __init s3_model(void)
{
	static struct icc_provider p = {
		.set = s3_noop, .aggregate = icc_std_aggregate, .get_bw = s3_zero,
		.xlate = of_icc_xlate_onecell,
	};
	static const char *const names[] = { "chm_apps", "qns_llcc", "llcc_mc", "ebi" };
	struct icc_node *n[4];
	struct icc_path *other;
	int i, ret;

	p.dev = s3_dev;
	icc_provider_init(&p);
	for (i = 0; i < ARRAY_SIZE(n); ++i) {
		n[i] = icc_node_create_dyn();
		if (IS_ERR(n[i]))
			return PTR_ERR(n[i]);
		ret = icc_node_set_name(n[i], &p, names[i]);
		if (ret)
			return ret;
		icc_node_add(n[i], &p);
		if (i % 2 && (ret = icc_link_create(n[i-1], n[i]->id)))
			return ret;
	}
	ret = icc_provider_register(&p);
	if (ret)
		return ret;
	other = icc_get(s3_dev, n[2]->name, n[3]->name);
	if (IS_ERR(other))
		return PTR_ERR(other);
	return icc_set_bw(other, 240000, 700000);
}

/* Provider names carry dynamic suffixes. Resolve the two exact SM8450
 * binding indices per provider instead of relying on a boot address. */
static struct icc_path *s3_path(const char *compatible, int from, int to,
				const char *src, const char *dst)
{
	struct device_node *np __free(device_node) =
		of_find_compatible_node(NULL, NULL, compatible);
	struct of_phandle_args spec = {
		.np = np, .args_count = 2, .args = { from, QCOM_ICC_TAG_ACTIVE_ONLY },
	};
	struct icc_node_data *a __free(kfree) = NULL;
	struct icc_node_data *b __free(kfree) = NULL;
	struct icc_path *path;

	if (s3_virtual) {
		char first[48], last[48];

		snprintf(first, sizeof(first), "%s@server3", src);
		snprintf(last, sizeof(last), "%s@server3", dst);
		path = icc_get(s3_dev, first, last);
	} else {
		if (!np || !of_device_is_available(np))
			return ERR_PTR(-ENODEV);
		a = of_icc_get_from_provider(&spec);
		if (IS_ERR(a))
			return ERR_CAST(no_free_ptr(a));
		spec.args[0] = to;
		b = of_icc_get_from_provider(&spec);
		if (IS_ERR(b))
			return ERR_CAST(no_free_ptr(b));
		if (!a->node || !b->node || !a->node->name || !b->node->name ||
		    !str_has_prefix(a->node->name, src) || !str_has_prefix(b->node->name, dst))
			return ERR_PTR(-ENODEV);
		path = icc_get(s3_dev, a->node->name, b->node->name);
	}
	if (IS_ERR_OR_NULL(path))
		return path ?: ERR_PTR(-ENODEV);
	if (path->num_nodes != 2 || (!s3_virtual &&
	    (path->reqs[0].node != a->node || path->reqs[1].node != b->node))) {
		icc_put(path);
		return ERR_PTR(-EINVAL);
	}
	icc_set_tag(path, QCOM_ICC_TAG_ACTIVE_ONLY);
	return path;
}

static int s3_paths(void)
{
	if (IS_ERR_OR_NULL(s3_llcc))
		s3_llcc = s3_path("qcom,sm8450-gem-noc", MASTER_APPSS_PROC,
				  SLAVE_LLCC, "chm_apps", "qns_llcc");
	if (IS_ERR(s3_llcc))
		return PTR_ERR(s3_llcc);
	if (IS_ERR_OR_NULL(s3_ddr))
		s3_ddr = s3_path("qcom,sm8450-mc-virt", MASTER_LLCC,
				 SLAVE_EBI1, "llcc_mc", "ebi");
	return PTR_ERR_OR_ZERO(s3_ddr);
}

static int s3_status(char *buf)
{
	struct icc_req *l = &s3_llcc->reqs[1], *d = &s3_ddr->reqs[1];
	int n;

	mutex_lock(&icc_bw_lock);
	n = scnprintf(buf, 256, "mode=%s model=%u synced=%u tag=%u units=kBps "
		      "llcc_req=%u llcc_avg=%u llcc_peak=%u ddr_req=%u ddr_avg=%u ddr_peak=%u\n",
		      s3_level < 0 ? "partial" : s3_levels[s3_level].name,
		      s3_virtual, synced_state, l->tag, l->peak_bw,
		      l->node->avg_bw, l->node->peak_bw, d->peak_bw,
		      d->node->avg_bw, d->node->peak_bw);
	mutex_unlock(&icc_bw_lock);
	return n;
}

static void s3_expire(struct work_struct *work);
static DECLARE_DELAYED_WORK(s3_release, s3_expire);

/* Raise DDR first. Drop LLCC first. Withdraw both on a failed change.
 * Keep a failed withdrawal visible and permit an explicit off retry. */
static int s3_change(int level)
{
	char line[256];
	int ret = 0, l, d;

	if (level > 0 && s3_level < 0)
		return -EIO;
	if (level > s3_level && level) {
		ret = icc_set_bw(s3_ddr, 0, s3_levels[level].ddr);
		if (!ret)
			ret = icc_set_bw(s3_llcc, 0, s3_levels[level].llcc);
	} else if (level && level < s3_level) {
		ret = icc_set_bw(s3_llcc, 0, s3_levels[level].llcc);
		if (!ret)
			ret = icc_set_bw(s3_ddr, 0, s3_levels[level].ddr);
	}
	if (ret || (!level && s3_level)) {
		l = icc_set_bw(s3_llcc, 0, 0);
		d = icc_set_bw(s3_ddr, 0, 0);
		s3_level = (l || d) ? -1 : 0;
		ret = ret ?: l ?: d;
	} else {
		s3_level = level;
	}
	if (s3_level > 0) {
		s3_deadline = jiffies + 150 * HZ;
		mod_delayed_work(system_percpu_wq, &s3_release, 150 * HZ);
	}
	s3_status(line);
	dev_info(s3_dev, "icc rc=%d %s", ret, line);
	return ret;
}

static void s3_expire(struct work_struct *work)
{
	mutex_lock(&s3_lock);
	if (s3_level > 0 && time_after_eq(jiffies, s3_deadline))
		s3_change(0);
	mutex_unlock(&s3_lock);
}

static ssize_t bandwidth_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	int ret;

	mutex_lock(&s3_lock);
	ret = s3_paths();
	if (!ret)
		ret = s3_status(buf);
	mutex_unlock(&s3_lock);
	return ret;
}

static ssize_t bandwidth_store(struct device *dev, struct device_attribute *attr,
			       const char *buf, size_t count)
{
	int i, ret;

	if (!uid_eq(current_euid(), KUIDT_INIT(1000)))
		return -EACCES;
	for (i = 0; i < ARRAY_SIZE(s3_levels); ++i) {
		size_t len = strlen(s3_levels[i].name);

		if ((count == len || (count == len + 1 && buf[len] == '\n')) &&
		    !memcmp(buf, s3_levels[i].name, len))
			break;
	}
	if (i == ARRAY_SIZE(s3_levels))
		return -EINVAL;
	mutex_lock(&s3_lock);
	ret = s3_paths();
	if (!ret)
		ret = s3_change(i);
	mutex_unlock(&s3_lock);
	return ret ? ret : count;
}
static DEVICE_ATTR(bandwidth, 0600, bandwidth_show, bandwidth_store);

/* An explicit read only. No probe-time reads, selector or clock writes.
 * The private generated constant is the last word of FYG8's MCCC syscon. */
static ssize_t dram_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	void __iomem *word;
	u32 ps = 0;

	if (s3_virtual)
		return sysfs_emit(buf, "model=1 dram=unavailable\n");
	if (!request_mem_region_exclusive(S3_PERIOD_WORD, sizeof(ps), "server3-period"))
		return -EBUSY;
	word = ioremap(S3_PERIOD_WORD, sizeof(ps));
	if (word) {
		ps = readl_relaxed(word);
		iounmap(word);
	}
	release_mem_region(S3_PERIOD_WORD, sizeof(ps));
	if (!word || !ps)
		return -EIO;
	return sysfs_emit(buf, "model=0 mccc_period_ps=%u mccc_Hz=%llu\n",
			  ps, div_u64(1000000000000ULL, ps));
}
static DEVICE_ATTR(dram, 0400, dram_show, NULL);

static int __init s3_init(void)
{
	struct device_attribute *attrs[] = { &dev_attr_bandwidth, &dev_attr_dram };
	int i, ret;

	s3_virtual = of_machine_is_compatible("linux,dummy-virt");
	if (!s3_virtual && !(of_machine_is_compatible("samsung,g0q") &&
			     of_machine_is_compatible("qcom,sm8450")))
		return 0;
	s3_dev = root_device_register("server3");
	if (IS_ERR(s3_dev))
		return PTR_ERR(s3_dev);
	if (s3_virtual) {
		ret = s3_model();
		if (ret)
			return ret;
	}
	for (i = 0; i < ARRAY_SIZE(attrs); ++i) {
		ret = device_create_file(s3_dev, attrs[i]);
		if (!ret)
			ret = sysfs_file_change_owner(&s3_dev->kobj, attrs[i]->attr.name,
						      KUIDT_INIT(1000), KGIDT_INIT(1000));
		if (ret)
			return ret;
	}
	return 0;
}
late_initcall(s3_init);

// SPDX-License-Identifier: GPL-2.0
/* SM8250 subset of drivers/cpufreq/qcom-cpufreq-hw.c. No boost, IRQ, clock
 * provider, regulator or ICC changes. Only vote at or below the handoff. */
#define ROWS 40
#define CAP_KHZ 1200000U
#define DOMAINS (MODEL ? 1 : 3)
#define PERF 0x320
struct domain {
	void __iomem *base;
	struct cpufreq_frequency_table table[ROWS + 1];
	u32 khz[ROWS], posts, rows, count, ceiling;
	cpumask_t mask;
	bool failed;
#if MODEL
	u32 regs[256];
#endif
};
static struct domain domains[DOMAINS];

static u32 epss_read(struct domain *d, unsigned int off)
{
#if MODEL
	return d->regs[off / 4];
#else
	return readl(d->base + off);
#endif
}

static int vote(struct domain *d, unsigned int n)
{
	unsigned int i, row;
	if (!fresh() || d->failed || n >= d->count)
		return -EPERM;
	row = d->table[n].driver_data;
	if (row >= d->rows || d->khz[row] > d->ceiling)
		return -ERANGE;
	for (i = 0; i < d->posts; i++) {
#if MODEL
		d->regs[PERF / 4 + i] = row;
#else
		writel(row, d->base + PERF + 4 * i);
#endif
		if (epss_read(d, PERF + 4 * i) != row) {
			d->failed = true;
			pr_err("Y2Q_BASE cpufreq readback stopped\n");
			return -EIO;
		}
	}
	return 0;
}

static int target(struct cpufreq_policy *policy, unsigned int n)
{
	return vote(policy->driver_data, n);
}

static struct domain *domain_of(unsigned int cpu)
{
	unsigned int i;

	for (i = 0; i < DOMAINS; i++)
		if (domains[i].count && cpumask_test_cpu(cpu, &domains[i].mask))
			return &domains[i];
	return NULL;
}

static unsigned int requested(unsigned int cpu)
{
	struct domain *d = domain_of(cpu);
	u32 row;

	if (!d || d->failed)
		return 0;
	row = epss_read(d, PERF);
	return row < d->rows ? d->khz[row] : 0;
}

static int policy_init(struct cpufreq_policy *policy)
{
	struct domain *d = domain_of(policy->cpu);

	if (!d)
		return -ENODEV;
	cpumask_copy(policy->cpus, &d->mask);
	policy->driver_data = d;
	policy->freq_table = d->table;
	policy->cpuinfo.transition_latency = 100000;
	policy->dvfs_possible_from_any_cpu = true;
	return 0;
}

static struct cpufreq_driver epss = {
	.name = "y2q-epss",
	.flags = CPUFREQ_HAVE_GOVERNOR_PER_POLICY,
	.init = policy_init,
	.get = requested,
	.verify = cpufreq_generic_frequency_table_verify,
	.target_index = target,
};

static bool allowed_opp(struct domain *d, u32 khz)
{
#if MODEL
	return true;
#else
	struct device_node *cpu, *table;
	bool found = false;

	cpu = of_cpu_device_node_get(cpumask_first(&d->mask));
	table = of_parse_phandle(cpu, "operating-points-v2", 0);
	of_node_put(cpu);
	if (!table)
		return false;
	for_each_available_child_of_node_scoped(table, opp) {
		u64 hz;

		if (!of_property_read_u64(opp, "opp-hz", &hz) && hz == khz * 1000ULL &&
		    !of_property_present(opp, "turbo-mode")) {
			found = true;
			break;
		}
	}
	of_node_put(table);
	return found;
#endif
}

static int read_lut(struct domain *d)
{
	bool normal[ROWS] = {};
	unsigned int i, n = 0, high = 0, limit = CAP_KHZ;
	u32 previous = 0;

	if (!(epss_read(d, 0) & 1))
		return -ENODEV;
	d->posts = (epss_read(d, 0xb0) & 1) ? cpumask_weight(&d->mask) : 1;
	for (i = 0; i < ROWS; i++) {
		u32 row = epss_read(d, 0x100 + 4 * i);
		u32 mv = epss_read(d, 0x200 + 4 * i) & 4095;
		u32 khz = row >> 30 ? (row & 255) * 19200 : 300000;
		u32 cores = (row >> 16) & 7;

		if (!mv || !khz || khz < previous)
			return -EINVAL;
		if (i && khz == previous)
			break;
		previous = d->khz[i] = khz;
		normal[i] = cores != 1 && allowed_opp(d, khz);
		if (normal[i])
			high = khz;
	}
	if (i == ROWS || i < 2)
		return -EINVAL;
	d->rows = i;
	for (i = 0; i < d->posts; i++) {
		u32 current_row = epss_read(d, PERF + i * 4);

		if (current_row >= d->rows || !normal[current_row])
			return -EINVAL;
		limit = min(limit, d->khz[current_row]);
	}
	for (i = 0; i < d->rows; i++) {
		if (!normal[i] || d->khz[i] > limit || d->khz[i] >= high)
			continue;
		d->table[n].driver_data = i;
		d->table[n++].frequency = d->khz[i];
	}
	if (!n)
		return -EINVAL;
	d->table[n].frequency = CPUFREQ_TABLE_END;
	d->ceiling = d->table[n - 1].frequency;
	d->count = n;
	return 0;
}

#if MODEL
static int map_domains(void)
{
	struct domain *d = domains;
	unsigned int i;
	static const u32 lut[] = { 0, 36, 61, 80, 90, 90 };

	if (fault("lab,stuck-freq")) {
		pr_info("Y2Q_TEST cpufreq blocked\n");
		for (;;)
			msleep(1000);
	}
	cpumask_copy(&d->mask, cpu_online_mask);
	d->regs[0] = 1;
	for (i = 0; i < ARRAY_SIZE(lut); i++) {
		d->regs[64 + i] = (i ? BIT(30) : 0) | ((i >= 4 ? 1 : 4) << 16) | lut[i];
		d->regs[128 + i] = 800;
	}
	d->regs[PERF / 4] = fault("lab,bad-row") ? 4 : 3;
	return 0;
}
#else
static bool rate_ok(struct device_node *np, const char *name, unsigned long expected)
{
	struct clk *clk = of_clk_get_by_name(np, name);
	unsigned long hz;

	if (IS_ERR(clk))
		return false;
	hz = clk_get_rate(clk);
	clk_put(clk);
	return hz == expected;
}

static int map_domains(void)
{
	struct device_node *np;
	unsigned int i;
	int ret = -ENODEV;

	np = of_find_compatible_node(NULL, NULL, "qcom,sm8250-cpufreq-epss");
	if (!np || !of_device_is_available(np) || num_online_cpus() != 8 ||
	    !rate_ok(np, "xo", 19200000) || !rate_ok(np, "alternate", 600000000))
		goto out;
	for (i = 0; i < 8; i++) {
		struct device_node *cpu = of_cpu_device_node_get(i);
		struct of_phandle_args args;
		int id = i < 4 ? 0 : i < 7 ? 1 : 2;
		int err = of_parse_phandle_with_args(cpu, "qcom,freq-domain",
						     "#freq-domain-cells", 0, &args);
		of_node_put(cpu);
		if (err)
			goto out;
		of_node_put(args.np);
		if (!cpu_online(i) || args.np != np || args.args_count != 1 || args.args[0] != id)
			goto out;
		cpumask_set_cpu(i, &domains[id].mask);
	}
	for (i = 0; i < DOMAINS; i++) {
		domains[i].base = of_iomap(np, i);
		if (!domains[i].base)
			goto out;
	}
	ret = 0;
out:
	of_node_put(np);
	return ret;
}
#endif

static int probe_epss(void *unused)
{
	unsigned int i;
	int ret;

	pr_info("Y2Q_BASE cpufreq start\n");
	ret = map_domains();
	if (ret)
		goto out;
	for (i = 0; i < DOMAINS; i++) {
		struct domain *d = &domains[i];

		ret = read_lut(d);
		if (ret)
			goto out;
		pr_info("Y2Q_BASE cpufreq domain=%u rows=%u cap_kHz=%u\n",
			i, d->count, d->ceiling);
	}
	/* Pre-validate every policy before the first write. Start at minimum. */
	for (i = 0; i < DOMAINS; i++) {
		ret = vote(&domains[i], 0);
		if (ret)
			goto out;
	}
	ret = cpufreq_register_driver(&epss);
out:
	pr_info("Y2Q_BASE cpufreq result=%d\n", ret);
	return 0;
}

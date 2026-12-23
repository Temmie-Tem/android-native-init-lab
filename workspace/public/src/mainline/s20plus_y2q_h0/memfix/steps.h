// SPDX-License-Identifier: GPL-2.0
#include <linux/mempath.h>
#include <linux/vmalloc.h>

/* Separate from the governor and TSENS sampler. The same pages and line
 * order are used throughout. Pin to the prime CPU for the entire comparison. */
struct mf_line { struct mf_line *next; u64 pad[7]; };
#define MF_BYTES (MODEL ? SZ_64K : SZ_16M)
#define MF_LINES (MF_BYTES / sizeof(struct mf_line))

static int mf_speed(struct mf_line *a, int step, const char *position)
{
	struct mf_line *p = a;
	u64 sum = 0, t, latency, elapsed;
	unsigned int i, j, n = MODEL ? MF_LINES : MF_LINES / 4;

	if (!fresh() || READ_ONCE(cooling))
		return -EAGAIN;
	t = ktime_get_ns();
	for (i = 0; i < n; i++)
		p = READ_ONCE(p->next);
	barrier();
	latency = ktime_get_ns() - t;
	t = ktime_get_ns();
	for (i = 0; i < MF_LINES; i++)
		for (j = 0; j < 7; j++)
			sum += a[i].pad[j];
	barrier_data(sum);
	elapsed = ktime_get_ns() - t;
	if (sum != MF_LINES * 7 || p < a || p >= a + MF_LINES || !elapsed)
		return -EIO;
	pr_info("Y2Q_MEM speed stage=%d %s cpu=%u cpu_kHz=%u bytes=%zu ns_per_hop=%llu stream_MB_s=%llu\n",
		step, position, raw_smp_processor_id(), READ_ONCE(domains[DOMAINS-1].request_khz),
		(size_t)MF_BYTES, div_u64(latency, n), div64_u64(MF_LINES * 56ULL * 1000, elapsed));
	cond_resched();
	return 0;
}

static void mf_llcc(void)
{
#if !MODEL
	struct device_node *np = of_find_compatible_node(NULL, NULL, "qcom,sm8250-llcc");
	int bank;

	if (!np)
		return;
	for (bank = 0; bank < 4; bank++) {
		struct resource res;
		void __iomem *base;

		if (of_address_to_resource(np, bank, &res) || resource_size(&res) < 0x21010)
			break;
		base = of_iomap(np, bank);
		if (!base)
			break;
		/* LLCC v2, SCID 1. No broadcast or activation writes. */
		pr_info("Y2Q_MEM CPUSS bank=%d status=%08x attr0=%08x attr1=%08x\n",
			bank, readl(base + 0x1004), readl(base + 0x21008), readl(base + 0x2100c));
		iounmap(base);
	}
	of_node_put(np);
#endif
}

static int mf_steps(void)
{
	const int path[] = { LLCC, LLCC, DDR, L3 };
	const char *const name[] = { "SH4", "SH0", "MC0+ACV", "L3" };
	struct mf_line *a;
	u32 high[PATH_COUNT] = {}, seed = 0x8250;
	int rc, step;
	unsigned int i, j;

#if !MODEL
	/* Leave startup and the held camera test alone. */
	while (ktime_get_seconds() < 18 && !READ_ONCE(stopped))
		msleep(250);
	if (!cpu_online(7) || set_cpus_allowed_ptr(current, cpumask_of(7)))
		return -ENODEV;
#endif
	if (!fresh())
		return -EAGAIN;
	pr_info("Y2Q_MEM inherited start\n");
	a = vzalloc(MF_BYTES);
	if (!a)
		return -ENOMEM;
	a[0].next = a;
	for (i = 0; i < MF_LINES; i++) {
		if (i) {
			seed ^= seed << 13;
			seed ^= seed >> 17;
			seed ^= seed << 5;
			j = seed % i;
			a[i].next = a[j].next;
			a[j].next = &a[i];
		}
		for (j = 0; j < 7; j++)
			a[i].pad[j] = 1;
	}
	rc = mf_speed(a, 0, "inherited");
	if (rc)
		goto done;
	rc = mf_begin();
	if (rc)
		goto done;
	requirements(1, 1862400, high);
	for (step = 1; step <= 4; step++) {
		int idx = path[step-1];

		pr_info("Y2Q_MEM start stage=%d name=%s peak=%u\n", step, name[step-1], high[idx]);
		rc = mf_speed(a, step, "before");
		if (rc || (rc = mf_stage(step)))
			break;
		rc = icc_set_bw(links[idx], 0, high[idx]);
		record_vote(idx, high[idx], rc, false);
		if (!rc)
			rc = mf_check(step);
		pr_info("Y2Q_MEM sent stage=%d rc=%d\n", step, rc);
		if (rc)
			break;
		msleep(20);
		rc = mf_speed(a, step, "after");
		if (rc)
			break;
	}
	if (!rc) {
		mf_release();
		pr_info("Y2Q_MEM stages done, sampling CPUSS\n");
		mf_llcc();
	}
done:
	vfree(a);
	pr_info("Y2Q_MEM end rc=%d\n", rc);
	return rc;
}

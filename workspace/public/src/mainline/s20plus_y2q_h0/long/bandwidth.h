// SPDX-License-Identifier: GPL-2.0
#include <linux/interconnect.h>
#include <linux/interconnect-provider.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include "rates.h"

enum { DDR, LLCC, L3, PATH_COUNT };
static struct icc_path *links[PATH_COUNT];

static u32 lookup_rate(const struct point *map, u32 khz)
{
	while (map[1].cpu && map->cpu < khz)
		map++;
	return map->rate;
}

static void requirements(unsigned int domain, u32 khz, u32 *peak)
{
	const struct point *const *map = domain ? big : little;
	int i;

	for (i = 0; i < PATH_COUNT; i++) {
		u32 v = lookup_rate(map[i], khz);
		/* devbw is in MiB/s, EPSS L3 in Hz with a 32-byte bus. */
		u64 bytes = (u64)v * (i == L3 ? 32 : SZ_1M);

		peak[i] = max(peak[i], (u32)div_u64(bytes, 1000));
	}
}

#if MODEL
#include "../drivers/interconnect/internal.h"
/* Test the ICC core and its provider callbacks. No synthetic success in board code. */
extern int y2q_l3_fixture(u32 peak);
static struct icc_provider sim_provider;
static struct icc_node *sim_dst[PATH_COUNT];

static int sim_get(struct icc_node *n, u32 *avg, u32 *peak)
{
	*avg = *peak = 0;
	return 0;
}

static int sim_set(struct icc_node *src, struct icc_node *dst)
{
	int i;

	for (i = 0; i < PATH_COUNT; i++)
		if (dst == sim_dst[i]) {
			pr_info_ratelimited("Y2Q_SIM ICC sink=%d peak=%u\n", i, dst->peak_bw);
			if (i == L3)
				return y2q_l3_fixture(dst->peak_bw);
			if (i == LLCC && fault("lab,bw-fail"))
				return -EIO;
			return 0;
		}
	return -EINVAL;
}

static int bandwidth_paths(void)
{
	struct icc_provider *p = &sim_provider;
	struct icc_node *src = icc_node_create_dyn();
	const char *const names[] = { "sim-ddr", "sim-llcc", "sim-l3" };
	int i;

	if (fault("lab,bw-missing") || IS_ERR(src))
		return -ENODEV;
	if (fault("lab,bw-block"))
		msleep(600000);
	p->dev = get_cpu_device(0);
	p->set = sim_set;
	p->get_bw = sim_get;
	p->aggregate = icc_std_aggregate;
	p->xlate = of_icc_xlate_onecell;
	icc_provider_init(p);
	if (icc_node_set_name(src, p, "sim-master"))
		return -ENOMEM;
	icc_node_add(src, p);
	for (i = 0; i < PATH_COUNT; i++) {
		sim_dst[i] = icc_node_create_dyn();
		if (IS_ERR(sim_dst[i]) || icc_node_set_name(sim_dst[i], p, names[i]))
			return -ENOMEM;
		icc_node_add(sim_dst[i], p);
		if (icc_link_nodes(src, &sim_dst[i]))
			return -EINVAL;
	}
	if (icc_provider_register(p))
		return -ENODEV;
	for (i = 0; i < PATH_COUNT; i++)
		links[i] = icc_get(p->dev, src->name, sim_dst[i]->name);
	return 0;
}
#else
extern int y2q_register_l3(void);

static int bandwidth_paths(void)
{
	struct device *cpu = get_cpu_device(0);
	struct device_node *np;
	struct platform_device *mon;
	int rc = y2q_register_l3();

	if (rc || !cpu)
		return rc ?: -ENODEV;
	/* Use the existing unclaimed CPU-to-LLCC consumer description. */
	np = of_find_compatible_node(NULL, NULL, "qcom,sm8250-cpu-bwmon");
	mon = np ? of_find_device_by_node(np) : NULL;
	of_node_put(np);
	if (!mon)
		return -ENODEV;
	links[LLCC] = of_icc_get_by_index(&mon->dev, 0);
	put_device(&mon->dev);
	links[DDR] = of_icc_get_by_index(cpu, 0);
	links[L3] = of_icc_get_by_index(cpu, 1);
	return 0;
}
#endif

static int bandwidth_thread(void *unused)
{
	u32 previous[PATH_COUNT] = {};
	int i, rc;
	bool first = true;

	pr_info("Y2Q_BW start\n");
	rc = bandwidth_paths();
	if (rc)
		goto failed;
	for (i = 0; i < PATH_COUNT; i++) {
		if (IS_ERR_OR_NULL(links[i])) {
			rc = PTR_ERR(links[i]) ?: -ENODEV;
			goto failed;
		}
	}
	while (!READ_ONCE(stopped)) {
		u32 req[PATH_COUNT] = {};

		for (i = 0; i < DOMAINS; i++) {
			u32 khz = READ_ONCE(domains[i].request_khz);

			if (!khz || khz > domains[i].ceiling || READ_ONCE(domains[i].failed)) {
				rc = -EINVAL;
				goto failed;
			}
			requirements(i, khz, req);
		}
		if (fresh() && memcmp(previous, req, sizeof(req))) {
			for (i = 0; i < PATH_COUNT; i++) {
				if (req[i] == previous[i])
					continue;
				rc = icc_set_bw(links[i], 0, req[i]);
				if (rc)
					goto failed;
				previous[i] = req[i];
			}
			if (first)
				pr_info("Y2Q_BW ready ddr=%u llcc=%u l3=%u\n", req[0], req[1], req[2]);
			first = false;
			pr_info_ratelimited("Y2Q_BW request kBps=%u/%u/%u\n", req[0], req[1], req[2]);
		}
		msleep(100);
	}
	return 0;
failed:
	pr_warn("Y2Q_BW disabled rc=%d\n", rc);
	return 0;
}

// SPDX-License-Identifier: GPL-2.0-only
/* One bounded scalar read at each transition, outside both ICC locks.
 * Keep the lines for the lab reader even if early printk rolls over. */
#include <linux/vmalloc.h>
#include <linux/ktime.h>
#include <linux/math64.h>
#include <linux/sizes.h>
static char s4_samples[4][144];
static unsigned long s4_seen;

static void s4_sample(unsigned int stage)
{
	static const char *const phase[] = { "sync-before", "sync-after",
					     "pcie-mem-first", "pcie-mem-next" };
	u64 begin, elapsed, sum = 0, *data;
	unsigned int i, cpu;
	char line[144];

	if (!(of_machine_is_compatible("samsung,g0q") ||
	      of_machine_is_compatible("linux,dummy-virt")) ||
	    test_and_set_bit(stage, &s4_seen))
		return;
	data = vzalloc(SZ_16M);
	if (!data)
		return;
	migrate_disable();
	cpu = smp_processor_id();
	begin = ktime_get_ns();
	for (i = 0; i < SZ_16M / sizeof(*data); ++i)
		sum += READ_ONCE(data[i]);
	elapsed = ktime_get_ns() - begin;
	migrate_enable();
	vfree(data);
	if (!elapsed || sum)
		return;
	scnprintf(line, sizeof(line), "S4_MEM %s ms=%llu cpu=%u MiB_s=%llu synced=%u",
		  phase[stage], div_u64(begin, NSEC_PER_MSEC), cpu,
		  div64_u64(16ULL * NSEC_PER_SEC, elapsed), READ_ONCE(synced_state));
	strscpy(s4_samples[stage], line, sizeof(line));
	smp_store_release(&s4_samples[stage][sizeof(line) - 1], 1);
	pr_info("%s\n", line);
}

static void s4_pcie(void)
{
	if (!test_bit(2, &s4_seen))
		s4_sample(2);
	else if (!test_bit(3, &s4_seen))
		s4_sample(3);
}

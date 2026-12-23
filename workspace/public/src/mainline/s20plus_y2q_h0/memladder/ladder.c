// SPDX-License-Identifier: GPL-2.0
#include <linux/atomic.h>
#include <linux/device.h>
#include <linux/init.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/ktime.h>
#include <linux/mm.h>
#include <linux/of.h>
#include <linux/sizes.h>
#include <linux/y2q-ladder.h>
#include <asm/sysreg.h>
#include <clocksource/arm_arch_timer.h>
#include "mccc.h"

#define VM IS_ENABLED(CONFIG_USB_DUMMY_HCD)
#define CHUNKS (VM ? 2 : 128)
#define LINES (SZ_128K / 64)
#define HOPS (VM ? 256 : 4096)
struct line { struct line *next; u64 word[7]; };
static struct line *pool[CHUNKS];
static atomic_t sequence, active;
static bool ready, genpd_pending, finished;
static void __iomem *period __maybe_unused;
static u32 rate;
static u64 epoch;

unsigned int ladder_period(void)
{
#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	return of_property_read_bool(of_root, "lab,no-period") ? 0 : 1302;
#else
	return period ? readl_relaxed(period) : 0;
#endif
}

unsigned long long ladder_hz(unsigned int ps)
{
	return !ps || ps == U32_MAX ? 0 : div_u64(1000000000000ULL, ps);
}

/* Never log a virtual or physical address, full descriptor or register dump. */
static void cache_policy(unsigned long va)
{
	pgd_t *pgd = pgd_offset_k(va);
	p4d_t *p4d = p4d_offset(pgd, va);
	pud_t *pud = pud_offset(p4d, va);
	u64 d, tcr = read_sysreg(tcr_el1), ctrl = read_sysreg(sctlr_el1);
	unsigned int idx;

	if (pud_leaf(*pud)) {
		d = pud_val(*pud);
	} else {
		pmd_t *pmd = pmd_offset(pud, va);

		if (pmd_leaf(*pmd))
			d = pmd_val(*pmd);
		else
			d = pte_val(*pte_offset_kernel(pmd, va));
	}
	idx = (d >> 2) & 7;
	pr_info("Y2Q_MAP EL=%llu M=%u C=%u I=%u attr=%u mair=%02llx sh=%llu irgn1=%llu orgn1=%llu sh1=%llu\n",
		read_sysreg(CurrentEL) >> 2, !!(ctrl & BIT(0)), !!(ctrl & BIT(2)), !!(ctrl & BIT(12)),
		idx, (read_sysreg(mair_el1) >> (8 * idx)) & 255, (d >> 8) & 3,
		(tcr >> 24) & 3, (tcr >> 26) & 3, (tcr >> 28) & 3);
}

static struct line *at_line(u32 index)
{
	return pool[index / LINES] + index % LINES;
}

/* Read-only after publication. No allocation, locks or waiting for another
 * measurement inside the device, genpd or clock paths. Report overlaps. */
void ladder(const char *phase, const char *edge, int rc)
{
	u32 ps, last, seq, cpu, i, j;
	struct line *p;
	u64 sum = 0, start, end, elapsed;
	int overlap;

	if (!smp_load_acquire(&ready))
		return;
	seq = atomic_inc_return(&sequence);
	if (seq > 200)
		return;
	overlap = atomic_inc_return(&active);
	cpu = raw_smp_processor_id();
	ps = ladder_period();
	p = at_line((seq * 9173U) % (CHUNKS * LINES));
	start = arch_timer_read_counter();
	for (i = 0; i < HOPS; i++)
		p = READ_ONCE(p->next);
	barrier_data(p);
	end = arch_timer_read_counter();
	for (j = seq & 1; j < CHUNKS; j += 2) {
		struct line *chunk = pool[j];

		for (i = 0; i < LINES; i++) {
			const u64 *w = chunk[i].word;

			sum += w[0] + w[1] + w[2] + w[3] + w[4] + w[5] + w[6];
		}
	}
	barrier_data(sum);
	elapsed = arch_timer_read_counter() - end;
	last = ladder_period();
	if (atomic_dec_return(&active) || seq != atomic_read(&sequence))
		overlap = 2;
	pr_info("Y2Q_STEP n=%u %s %s rc=%d us=%llu cpu=%u/%u overlap=%d ps=%u/%u mccc_Hz=%llu hop_ns=%llu MB_s=%llu ok=%d\n",
		seq, phase, edge, rc, div_u64((start - epoch) * 1000000, rate), cpu,
		raw_smp_processor_id(), overlap > 1, ps, last, ladder_hz(last),
		div_u64((end - start) * 1000000000ULL, rate) / HOPS,
		elapsed ? div64_u64(CHUNKS / 2 * LINES * 56ULL * rate, elapsed) / 1000000 : 0,
		sum == CHUNKS / 2 * LINES * 7 && p != NULL && end > start && elapsed);
}

void __init ladder_start(void)
{
	unsigned int i, j, seed = 0x8250;
	const unsigned int order = get_order(SZ_128K);

	pr_info("Y2Q_STEP prepare chunks=%u hops=%u\n", CHUNKS, HOPS);
#if !IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	period = ioremap(Y2Q_PERIOD, sizeof(u32));
#endif
	rate = arch_timer_get_rate();
	if (!rate) {
		pr_warn("Y2Q_STEP timer unavailable\n");
		return;
	}
	epoch = arch_timer_read_counter();
	pr_info("Y2Q_STEP counter_Hz=%u\n", rate);
	for (i = 0; i < CHUNKS; i++) {
		pool[i] = (void *)__get_free_pages(GFP_KERNEL | __GFP_NORETRY | __GFP_NOWARN, order);
		if (!pool[i]) {
			while (i)
				free_pages((unsigned long)pool[--i], order);
			pr_warn("Y2Q_STEP allocation refused\n");
			return;
		}
	}
	cache_policy((unsigned long)pool[0]);
	for (i = 0; i < CHUNKS * LINES; i++) {
		struct line *cur = at_line(i);

		if (i) {
			struct line *prev;

			seed ^= seed << 13;
			seed ^= seed >> 17;
			seed ^= seed << 5;
			prev = at_line(seed % i);
			cur->next = prev->next;
			prev->next = cur;
		} else {
			cur->next = cur;
		}
		for (j = 0; j < 7; j++)
			cur->word[j] = 1;
	}
	smp_store_release(&ready, true);
	ladder("pre-smp", "first", 0);
}

static int __init ladder_early(void)
{
	ladder("early_initcall", "sample", 0);
	return 0;
}
early_initcall(ladder_early);

void ladder_device(struct device *dev, const char *name, const char *edge, int rc)
{
	const char *compat;

	if (!name || READ_ONCE(finished))
		return;
	if (strcmp(name, "gcc-sm8250") && strcmp(name, "qcom_scm") &&
	    strcmp(name, "rpmh") && strcmp(name, "arm-smmu") &&
	    strcmp(name, "qcom-rpmhpd") && strcmp(name, "qnoc-sm8250") &&
	    strcmp(name, "bcm_voter") && strcmp(name, "clk-rpmh"))
		return;
	if (!of_property_read_string(dev->of_node, "compatible", &compat))
		name = compat;
	ladder(name, edge, rc);
}

void ladder_genpd_begin(void)
{
	WRITE_ONCE(genpd_pending, true);
}

void ladder_genpd(const char *edge, int rc)
{
	if (READ_ONCE(genpd_pending) && !READ_ONCE(finished))
		ladder("genpd-work", edge, rc);
}

void ladder_finish(void)
{
	WRITE_ONCE(finished, true);
}

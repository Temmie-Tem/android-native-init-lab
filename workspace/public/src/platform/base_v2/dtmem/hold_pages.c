// SPDX-License-Identifier: GPL-2.0
/* FYG8 H0, image C. Hold two released regions for 25 minutes and check
 * that nothing else writes them. One shot, loaded by the late BV21 helper.
 *
 * alloc_contig_range() takes exactly the requested frames or none, so no page
 * outside the two regions is ever allocated here. A frame that is in use and
 * cannot move stays with its owner and counts as not covered.
 *
 * The mapping is the normal cacheable linear map. Every write is followed by
 * clean+invalidate to the point of coherency. Lines therefore stay clean while
 * we wait, a later eviction cannot hide a foreign write, and each check first
 * drops the CPU copy and reads what the memory system holds.
 */
#include <linux/bitmap.h>
#include <linux/delay.h>
#include <linux/gfp.h>
#include <linux/ktime.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/sched/signal.h>
#include <linux/sizes.h>
#include <asm/barrier.h>

#define CHUNK 512UL		/* 2 MiB, one pageblock */
#define MAX_BAD_LINES 8
#define PAGES(a, b) (((b) - (a)) >> PAGE_SHIFT)
#define RDX_PAGES PAGES(0x800c00000ULL, 0x80b900000ULL)
#define HOLE_PAGES PAGES(0x81200000ULL, 0x83e00000ULL)
static_assert(PAGE_SIZE == 4096 && RDX_PAGES == 44288 && HOLE_PAGES == 11264);

/* The phone always uses 60000. A shorter minute exists for VM tests. */
static unsigned int minute_ms = 60000;
module_param(minute_ms, uint, 0400);

static DECLARE_BITMAP(rdx_map, RDX_PAGES);
static DECLARE_BITMAP(hole_map, HOLE_PAGES);
static struct region {
	const char *name;
	unsigned long first, pages, held, bad, first_bad, last_bad;
	unsigned int bad_lines, settle;	/* settle: minute_ms / settle */
	unsigned long *map;
} regions[] = {
	{ "rdx", 0x800c00000ULL >> PAGE_SHIFT, RDX_PAGES, .settle = 1200, .map = rdx_map },
	{ "hole", 0x81200000ULL >> PAGE_SHIFT, HOLE_PAGES, .settle = 120, .map = hole_map },
};
static bool mismatch;

static u64 pattern(unsigned long pfn, unsigned int word, u64 flip)
{
	return flip ^ 0xa55ac33c96696996ULL ^ (((u64)pfn << PAGE_SHIFT) + word * sizeof(u64));
}

/* Clean and invalidate one page to the point of coherency. */
static void drop_cache(const void *addr)
{
	const char *p = addr, *end = p + PAGE_SIZE;
	unsigned int line = 4 << ((read_sysreg(ctr_el0) >> 16) & 15);

	dsb(sy);
	for (; p < end; p += line)
		asm volatile("dc civac, %0" : : "r" (p) : "memory");
	dsb(sy);
}

static void fill(unsigned long pfn, u64 flip)
{
	u64 *words = page_address(pfn_to_page(pfn));
	unsigned int i;

	for (i = 0; i < PAGE_SIZE / sizeof(*words); i++)
		WRITE_ONCE(words[i], pattern(pfn, i, flip));
	drop_cache(words);
}

static void check(struct region *r, unsigned long pfn, u64 flip, int pass)
{
	u64 *words = page_address(pfn_to_page(pfn)), got;
	unsigned int i;

	drop_cache(words);
	for (i = 0; i < PAGE_SIZE / sizeof(*words); i++) {
		got = READ_ONCE(words[i]);
		if (likely(got == pattern(pfn, i, flip)))
			continue;
		mismatch = true;
		r->bad++;
		r->first_bad = min(r->first_bad ?: pfn, pfn);
		r->last_bad = max(r->last_bad, pfn);
		if (r->bad_lines++ < MAX_BAD_LINES)
			pr_info("BV2 hold BAD pass=%d region=%s pfn=%lx off=%zx want=%016llx got=%016llx\n",
				pass, r->name, pfn, i * sizeof(*words),
				pattern(pfn, i, flip), got);
		return;		/* one count per page and pass */
	}
}

/* Free frames right now, without a lock. Anything else has already been used
 * by this kernel, so its first access was not the one announced here. */
static unsigned long free_frames(unsigned long pfn, unsigned long end)
{
	unsigned long count = 0;

	while (pfn < end) {
		struct page *page = pfn_to_page(pfn);
		unsigned long n = 1;

		if (PageBuddy(page)) {
			unsigned long order = READ_ONCE(page_private(page));

			n = order <= MAX_PAGE_ORDER ? 1UL << order : 1;
			count += min(n, end - pfn);
		}
		pfn += n;
	}
	return count;
}

static int acquire(struct region *r, u64 end)
{
	unsigned long chunks = DIV_ROUND_UP(r->pages, CHUNK), step, bit, pfn;
	struct sysinfo info;

	for (step = 0; step < chunks; step++) {
		/* middle, one below, one above, two below, ... */
		long at = chunks / 2 + (step & 1 ? -(long)(step + 1) / 2 : (long)step / 2);
		unsigned long base = r->first + at * CHUNK;
		unsigned long size = min(CHUNK, r->first + r->pages - base);
		int rc;

		si_meminfo(&info);
		if (info.freeram < SZ_256M / PAGE_SIZE || ktime_get_boottime_ns() >= end) {
			pr_info("BV2 hold short region=%s chunks=%lu/%lu\n", r->name, step, chunks);
			return 0;
		}
		/* Name the range and let the console drain before the first access. */
		pr_info("BV2 hold touch region=%s step=%lu/%lu pfn=%lx-%lx free=%lu\n",
			r->name, step + 1, chunks, base, base + size - 1,
			free_frames(base, base + size));
		if (schedule_timeout_killable(msecs_to_jiffies(minute_ms / r->settle)))
			return -EINTR;
		/* Whole pageblock or nothing. Movable users are migrated out by
		 * the kernel, one fixed user keeps the block out of the test. */
		rc = alloc_contig_range(base, base + size, ACR_FLAGS_NONE,
					GFP_KERNEL | __GFP_NOWARN);
		if (fatal_signal_pending(current)) {
			if (!rc)
				free_contig_range(base, size);
			return -EINTR;
		}
		if (rc) {
			pr_info("BV2 hold busy region=%s pfn=%lx rc=%d\n", r->name, base, rc);
			continue;
		}
		bitmap_set(r->map, base - r->first, size);
		r->held += size;
		/* Load first. A refused load names its address, a refused store
		 * may only appear later as an asynchronous SError. */
		for_each_set_bit(bit, r->map + (base - r->first) / BITS_PER_LONG, size) {
			pfn = base + bit;
			(void)READ_ONCE(*(u64 *)page_address(pfn_to_page(pfn)));
			dsb(sy);
		}
		for_each_set_bit(bit, r->map + (base - r->first) / BITS_PER_LONG, size) {
			fill(base + bit, 0);
			check(r, base + bit, 0, 0);
			cond_resched();
		}
	}
	return 0;
}

static void report(int pass, u64 since, u64 flip)
{
	struct region *r;

	for (r = regions; r < regions + ARRAY_SIZE(regions); r++) {
		unsigned long tenths = r->held * 1000 / r->pages;

		pr_info("BV2 hold pass=%d at=%llus inverted=%d region=%s held=%lu/%lu cover=%lu.%lu%% bad=%lu\n",
			pass, div_u64(ktime_get_boottime_ns() - since, NSEC_PER_SEC), !!flip,
			r->name, r->held, r->pages, tenths / 10, tenths % 10, r->bad);
	}
}

/* Bad pages are recounted in every pass. The PFN bounds cover all passes. */
static int sweep(int pass, u64 since, u64 flip, bool write)
{
	struct region *r;
	unsigned long bit;

	for (r = regions; r < regions + ARRAY_SIZE(regions); r++) {
		r->bad = 0;
		for_each_set_bit(bit, r->map, r->pages) {
			if (fatal_signal_pending(current))
				return -EINTR;
			if (write)
				fill(r->first + bit, flip);
			else
				check(r, r->first + bit, flip, pass);
			cond_resched();
		}
	}
	if (!write)
		report(pass, since, flip);
	return 0;
}

static int wait_until(u64 when)
{
	s64 left;

	while ((left = when - ktime_get_boottime_ns()) > 0)
		if (schedule_timeout_killable(nsecs_to_jiffies(left) + 1) ||
		    fatal_signal_pending(current))
			return -EINTR;
	return 0;
}

static int __init hold_pages_init(void)
{
	/* Minutes after the last region is filled. The inverse is written
	 * right after the 20 minute check. */
	static const unsigned int plan[] = { 1, 5, 10, 20, 21, 25 };
	u64 minute, start = ktime_get_boottime_ns(), since, flip = 0;
	struct region *r;
	unsigned long bit;
	int rc = 0, pass = 0;

	if (minute_ms < 1200 || minute_ms > 60000)
		return -EINVAL;
	minute = (u64)minute_ms * NSEC_PER_MSEC;
	for (r = regions; !rc && r < regions + ARRAY_SIZE(regions); r++) {
		rc = acquire(r, start + 2 * minute);
		pr_info("BV2 hold ready region=%s held=%lu/%lu bad=%lu rc=%d\n",
			r->name, r->held, r->pages, r->bad, rc);
	}
	since = ktime_get_boottime_ns();
	while (!rc && pass < ARRAY_SIZE(plan)) {
		rc = wait_until(since + plan[pass] * minute);
		if (!rc)
			rc = sweep(pass + 1, since, flip, false);
		if (rc)
			break;
		if (plan[pass++] == 20) {
			flip = ~0ULL;
			rc = sweep(0, since, flip, true);
		}
	}

	for (r = regions; r < regions + ARRAY_SIZE(regions); r++)
		if (r->last_bad)
			pr_info("BV2 hold BAD-RANGE region=%s pfn=%lx-%lx\n",
				r->name, r->first_bad, r->last_bad);
	if (!rc && !regions[0].held && !regions[1].held)
		rc = -ENODATA;
	/* After any mismatch no page of either region goes back to the
	 * allocator. They stay unused until the reset at the end of the run. */
	if (!mismatch)
		for (r = regions; r < regions + ARRAY_SIZE(regions); r++)
			for_each_set_bit(bit, r->map, r->pages)
				free_contig_range(r->first + bit, 1);
	pr_info("BV2 hold final verdict=%s passes=%d/%zu rdx=%lu/%lu hole=%lu/%lu held_s=%llu pages=%s rc=%d\n",
		mismatch ? "BAD" : rc ? "INCOMPLETE" : "CLEAN", pass, ARRAY_SIZE(plan),
		regions[0].held, regions[0].pages, regions[1].held, regions[1].pages,
		div_u64(ktime_get_boottime_ns() - since, NSEC_PER_SEC),
		mismatch ? "kept" : "freed", rc);
	return mismatch ? -EIO : rc;
}

module_init(hold_pages_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("FYG8 long hold of released memory, RDX region and 44 MiB hole");

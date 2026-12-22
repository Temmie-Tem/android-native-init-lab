// SPDX-License-Identifier: GPL-2.0
/* FYG8 H0. Only the late BV21 helper loads this one-shot module. */
#include <linux/ktime.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/sched.h>
#include <linux/sizes.h>

#define FIRST (0x800c00000ULL >> PAGE_SHIFT)
#define LIMIT (0x80b900000ULL >> PAGE_SHIFT)
static_assert(PAGE_SIZE == 4096 && LIMIT - FIRST == 44288);

static u64 pattern(unsigned long index, unsigned int word)
{
	return 0xa55ac33c96696996ULL ^ ((index << PAGE_SHIFT) + word * sizeof(u64));
}

static int __init rdx_pages_init(void)
{
	LIST_HEAD(held);
	LIST_HEAD(selected);
	struct page *page, *next;
	struct sysinfo info;
	unsigned long budget, scanned = 0, hits = 0, checked = 0;
	u64 start = ktime_get_boottime_ns();
	int rc = 0;

	/* Hold every allocation until the end. No double counting, migration
	 * of a userspace mapping, targeted allocation or use of a stale PFN. */
	si_meminfo(&info);
	budget = min_t(unsigned long, SZ_1G / PAGE_SIZE, info.freeram / 4);
	while (scanned < budget && hits < LIMIT - FIRST) {
		unsigned long pfn;
		if (!(scanned % 256)) {
			cond_resched();
			si_meminfo(&info);
			if (info.freeram < SZ_256M / PAGE_SIZE ||
			    ktime_get_boottime_ns() - start >= 4 * NSEC_PER_SEC)
				break;
		}
		page = alloc_page(GFP_NOWAIT | __GFP_NOMEMALLOC);
		if (!page)
			break;
		scanned++;
		pfn = page_to_pfn(page);
		if (pfn >= FIRST && pfn < LIMIT) {
			list_add_tail(&page->lru, &selected);
			hits++;
		} else {
			list_add_tail(&page->lru, &held);
		}
	}

	pr_info("BV2 rdx-before scanned=%lu selected=%lu\n", scanned, hits);
	list_for_each_entry(page, &selected, lru) {
		unsigned long pfn = page_to_pfn(page);
		unsigned int i;
		u64 *words;

		if (pfn < FIRST || pfn >= LIMIT) {
			rc = -ERANGE;
			goto done;
		}
		if (ktime_get_boottime_ns() - start >= 8 * NSEC_PER_SEC) {
			rc = -ETIMEDOUT;
			goto done;
		}
		words = page_address(page);
		for (i = 0; i < PAGE_SIZE / sizeof(*words); i++)
			WRITE_ONCE(words[i], pattern(pfn - FIRST, i));
		cond_resched();
	}
	/* Verify in a separate pass while still holding every page. */
	mb();
	list_for_each_entry(page, &selected, lru) {
		unsigned long pfn = page_to_pfn(page);
		unsigned int i;
		u64 *words = page_address(page);

		if (ktime_get_boottime_ns() - start >= 8 * NSEC_PER_SEC) {
			rc = -ETIMEDOUT;
			goto done;
		}
		for (i = 0; i < PAGE_SIZE / sizeof(*words); i++) {
			if (READ_ONCE(words[i]) != pattern(pfn - FIRST, i)) {
				rc = -EIO;
				goto done;
			}
		}
		checked++;
		cond_resched();
	}
done:
	pr_info("BV2 rdx-after verified=%lu selected=%lu rc=%d\n", checked, hits, rc);
	list_splice(&selected, &held);
	list_for_each_entry_safe(page, next, &held, lru) {
		list_del(&page->lru);
		__free_page(page);
		cond_resched();
	}
	return rc;
}

module_init(rdx_pages_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("FYG8 bounded allocator-owned RDX page comparison");

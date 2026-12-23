// SPDX-License-Identifier: GPL-2.0
/* Keep the dynamic allocation exclusive through the last comparison. Do not
 * turn a numerical address match alone into ownership of a physical range. */
#define HEAP_BYTES (MODEL ? SZ_2M : SZ_1G)
static struct reserved_mem *camera_heap(void)
{
	struct device_node *np = of_find_node_by_path("/reserved-memory/camera_mem_region");
	struct reserved_mem *r = NULL;
	u64 size, align, range[2];
	u32 rbin;

	if (!np || !of_device_is_available(np) || of_get_property(np, "reg", NULL) ||
	    of_property_present(np, "compatible") || of_property_present(np, "no-map") ||
	    of_property_present(np, "reusable") || np->phandle ||
	    !of_property_present(np, "ion,recyclable") ||
	    of_property_read_u64(np, "size", &size) || size != HEAP_BYTES ||
	    of_property_read_u64(np, "alignment", &align) ||
	    align != (MODEL ? SZ_2M : SZ_32M) ||
	    of_property_read_u32(np, "rbin_size", &rbin) || rbin != (800U << 20))
		goto out;
	if (!MODEL && (of_property_count_u64_elems(np, "alloc-ranges") != 2 ||
		       of_property_read_u64_array(np, "alloc-ranges", range, 2) ||
		       range[0] != 0x180000000ULL || range[1] != 2ULL * SZ_1G))
		goto out;
	r = of_reserved_mem_lookup(np);
	if (r && (r->ops || !r->base || r->size != HEAP_BYTES || !IS_ALIGNED(r->base, align) ||
		  (!MODEL && r->base != 0x1c0000000ULL)))
		r = NULL;
out:
	of_node_put(np);
	return r;
}

static u64 pattern(unsigned long i)
{
	return 0xa55a96695aa56996ULL ^ (i * 0x9e3779b97f4a7c15ULL);
}

static int test_heap(void *unused)
{
	unsigned long i, pages = HEAP_BYTES / PAGE_SIZE, words = HEAP_BYTES / sizeof(u64);
	unsigned long filled = 0, checked = 0, bad = 0, released = 0;
	struct reserved_mem *r;
	u64 *p;

	pr_info("Y2Q_BASE heap start\n");
	r = camera_heap();
	if (!r)
		goto done;
	for (i = 0; i < pages; i++) {
		unsigned long pfn = PHYS_PFN(r->base) + i;
		struct page *page = pfn_to_online_page(pfn);

		if (!page || !PageReserved(page) || page_count(page) != 1 ||
		    !virt_addr_valid(page_address(page)))
			goto done;
		if (!(i % 256))
			cond_resched();
	}
	p = phys_to_virt(r->base);
	for (i = 0; i < words; i++) {
		if (!(i % 32768)) {
			cond_resched();
			if (!fresh())
				goto done;
		}
		WRITE_ONCE(p[i], pattern(i));
		filled++;
	}
	mb();
	msleep(1000);
#if MODEL
	if (fault("lab,mismatch"))
		p[words - 1] ^= 1;
#endif
	for (i = 0; i < words; i++) {
		if (!(i % 32768)) {
			cond_resched();
			if (!fresh())
				goto done;
		}
		bad += READ_ONCE(p[i]) != pattern(i);
		checked++;
	}
	if (bad || !fresh())
		goto done;
	/* No phandle or client. Retire the lookup before exposing the pages. */
	r->size = 0;
	r->base = 0;
	for (i = 0; i < pages; i += 256) {
		void *start = (char *)p + i * PAGE_SIZE;

		released += free_reserved_area(start, start + 256 * PAGE_SIZE, -1, NULL);
		cond_resched();
	}
done:
	pr_info("Y2Q_BASE heap written=%lu verified=%lu mismatch=%lu released_pages=%lu\n",
		filled, checked, bad, released);
	return 0;
}

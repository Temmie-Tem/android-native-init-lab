// SPDX-License-Identifier: GPL-2.0
/* Four rotating 128 KiB chunks, full cache lines, 448 KiB counted. The
 * 16 MiB rotation exceeds the caches. No allocation or cache maintenance. */
static atomic_t cursor;

unsigned int ladder_speed(void)
{
	unsigned int first, i, j, n = VM ? 1 : 4;
	u64 start, ticks, s = 0;

	if (!smp_load_acquire(&ready))
		return 0;
	first = atomic_fetch_add(n, &cursor);
	start = arch_timer_read_counter();
	for (j = 0; j < n; j++) {
		struct line *chunk = pool[(first + j) % CHUNKS];

		for (i = 0; i < LINES; i++) {
			const u64 *w = chunk[i].word;

			s += w[0] + w[1] + w[2] + w[3] + w[4] + w[5] + w[6];
		}
	}
	barrier_data(s);
	ticks = arch_timer_read_counter() - start;
	if (s != n * LINES * 7 || !ticks)
		return 0;
	return div64_u64(n * LINES * 56ULL * rate, ticks) / 1000000;
}

/* Independent, bounded timing of the competing streams. Log both edges
 * of the timed interval. No serialization of the actual workers. */
void ladder_fine(const char *stage, int state)
{
	unsigned int cpu, mb, i, k;
	struct line *p;
	u64 start, chain, end, estimate, ticks, a = 1;

	if (!smp_load_acquire(&ready))
		return;
	cpu = raw_smp_processor_id();
	p = at_line((atomic_read(&cursor) * 8191U) % (CHUNKS * LINES));
	start = arch_timer_read_counter();
	for (i = 0; i < 512; i++)
		p = READ_ONCE(p->next);
	barrier_data(p);
	chain = arch_timer_read_counter();
	mb = ladder_speed();
	end = arch_timer_read_counter();
	for (k = 0; k < 256; k++)
		asm volatile(".rept 64\n add %0, %0, #1\n .endr" : "+r" (a));
	ticks = arch_timer_read_counter() - end;
	estimate = ticks ? div64_u64((a - 1) * rate, ticks) / 1000000 : 0;
	pr_info("Y2Q_FINE %s state=%d cpu=%u/%u us=%llu..%llu hop_ns=%llu MB_s=%u add_M_s=%llu\n",
		stage, state, cpu, raw_smp_processor_id(),
		div_u64((start - epoch) * 1000000, rate), div_u64((end - epoch) * 1000000, rate),
		div_u64((chain - start) * 1000000000ULL, rate) / 512, mb, estimate);
}

/* Peer-side completion fault model for the S22+ Wi-Fi completion H0.
 * Included by station-ring-sleep/revision-net.inc (TCM ring indices).
 *
 * The peer withholds every TX completion (written to host memory, index not
 * published, no interrupt) until the driver has filled the 512-slot flow ring.
 * It then injects exactly one fault and never sends another interrupt until
 * the driver has consumed the whole batch:
 *   index      interrupt first; producer index published 60 ms after the
 *              driver's first read of it (the driver read the stale value)
 *   quick      as index, but published right after that first read returns
 *   marker     producer index published, then interrupt; the first
 *              descriptor's modulo-253 marker is stale and is corrected
 *              60 ms after the driver's first index read
 *   markerlate as marker, corrected after 1000 ms (beyond the 768 ms wait)
 *   bell       no interrupt at all; index published 150 ms after the fill
 *   none       control: no fault, ordinary interrupts throughout
 */
enum phase { FILL, WAIT_READ, HOLD, PUBLISHED, RUN };
static enum phase phase;
static unsigned batch, irq_before, probes, stale_reads, drained;
static long next_event, fault_at, read_at, published_at, drain_ms = -1;
static const size_t tx_write = index0 + 0x80 + 4, tx_read = index0 + 0xc0 + 4;
static unsigned tx_backlog, backlog_resumes;
static long now_ms(void);
static void service(vfu_ctx_t *c);

static bool marker_case(void) { return !strncmp(scenario, "marker", 6); }
static long hold_ms(void)
{
	if (!strcmp(scenario, "markerlate"))
		return 1000;
	if (!strcmp(scenario, "quick"))
		return 0;
	return 60;
}

static void fault_init(void)
{
	if (!strcmp(scenario, "none"))
		phase = RUN;
}

static void publish_batch(vfu_ctx_t *c)
{
	uint32_t marker = 254 % 253;

	if (marker_case()) {
		if (!transfer(c, get64(descriptors + 3*16 + 8) + tx_size() - 4,
			      &marker, sizeof(marker), true))
			errx(1, "marker DMA");
	} else {
		set16(tx_write, batch);
	}
	/* Consumed flow-ring slots become visible too. No interrupt. */
	set16(index0 + 0x40 + 4*flows[0].id, flows[0].rd);
	phase = PUBLISHED;
	published_at = now_ms();
	next_event = 0;
	printf("PUBLISH t=%ld producer=%u consumer=%u flow_rd=%u irq=%u since_read=%ld\n",
	       published_at - fault_at, get16(tx_write), get16(tx_read), flows[0].rd,
	       deliveries, read_at ? published_at - read_at : -1);
}

static void fault_tick(vfu_ctx_t *c)
{
	next_event = 0;
	if (phase == HOLD) {
		publish_batch(c);
		return;
	}
	if (phase != FILL || tx_out != 511 || !flows[0].open)
		errx(1, "batch mismatch phase=%u tx_out=%u", phase, tx_out);
	batch = tx_out;
	irq_before = deliveries;
	fault_at = now_ms();
	if (!strcmp(scenario, "bell")) {
		printf("FAULT bell producer=%u consumer=%u irq=%u\n",
		       get16(tx_write), get16(tx_read), deliveries);
		publish_batch(c);
		return;
	}
	if (marker_case())
		set16(tx_write, batch);
	phase = WAIT_READ;
	irq_status |= 1;
	notify(c);
	printf("FAULT %s producer=%u consumer=%u irq_before=%u irq_after=%u\n",
	       scenario, get16(tx_write), get16(tx_read), irq_before, deliveries);
}

/* Runs after the value for this access was copied to or from the BAR. */
static void watch_index(vfu_ctx_t *c, size_t addr, bool write)
{
	if (!write && addr == tx_write) {
		probes++;
		if (phase == WAIT_READ) {
			read_at = now_ms();
			printf("READ t=%ld producer=%u consumer=%u irq=%u\n",
			       read_at - fault_at, get16(tx_write), get16(tx_read), deliveries);
			phase = HOLD;
			if (!hold_ms())
				publish_batch(c);
			else
				next_event = read_at + hold_ms();
		} else if (phase == HOLD) {
			stale_reads++;
		}
	}
	if (write && addr == tx_read && phase == RUN && tx_backlog) {
		tx_backlog = 0;
		backlog_resumes++;
		service(c);
	}
	if (write && addr == tx_read && phase == PUBLISHED && get16(tx_read) == batch) {
		drain_ms = now_ms() - published_at;
		drained = 1;
		printf("DRAIN batch=%u irq=%u after_publish_ms=%ld\n", batch, deliveries, drain_ms);
		phase = RUN;
		/* Back to ordinary behaviour: publish whatever was completed while
		 * the batch was outstanding, then signal normally. */
		set16(tx_write, tx_out);
		set16(index0 + 0x40 + 4*flows[0].id, flows[0].rd);
		irq_status |= 1;
		notify(c);
	}
}

static void fill_check(void)
{
	if (phase == FILL && tx_out == 511 && !next_event) {
		next_event = now_ms() + (!strcmp(scenario, "bell") ? 150 : 800);
		printf("FILLED tx_out=%u flow_rd=%u\n", tx_out, flows[0].rd);
	}
}

static void fault_end(void)
{
	printf("FAULT_END case=%s phase=%u batch=%u irq_before=%u irq_total=%u "
	       "producer=%u consumer=%u probes=%u stale_reads_in_hold=%u drained=%u "
	       "drain_ms=%ld frames=%u foreign=%u backlog_resumes=%u errors=%u neterr=%u\n",
	       scenario, phase, batch, irq_before, deliveries, get16(tx_write),
	       get16(tx_read), probes, stale_reads, drained, drain_ms, txframes,
	       other, backlog_resumes, errors, neterr);
}

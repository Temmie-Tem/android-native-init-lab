/* Peer-side control reply faults, added to the 17 December endpoint model.
 * The first sta_info query is answered wrongly, later ones normally:
 *   ctl-slow   reply and interrupt after 2060 ms (just past the 2 s wait)
 *   ctl-quiet  reply published after 1000 ms, no interrupt at all
 *   ctl-late   reply and interrupt after 2600 ms, after the retry finished
 *   ctl-cross  as ctl-late, while the retry itself is answered after 900 ms
 *   ctl-drop   never answered
 *   ctl-dead   the endpoint stops reading every ring from here on */
static struct held { long at; bool quiet; uint8_t row[24], data[2048]; uint16_t size; uint64_t addr; } held[2];
static unsigned ctl_queries, ctl_released, ctl_dropped;
static bool ctl_dead;

static bool ctl_case(const char *n) { return !strcmp(scenario, n); }

static bool ctl_release(vfu_ctx_t *c, struct held *h)
{
	h->at = 0;
	ctl_released++;
	printf("CTL release tag=%u quiet=%d\n", u16le(h->row + 14), h->quiet);
	if ((h->size && !transfer(c, h->addr, h->data, h->size, true)) ||
	    !completion(c, h->row) || !index_value(c, 2, &remote_write, true))
		return false;
	if (!h->quiet) {
		irq_status |= 1;
		notify(c);
	}
	return true;
}

/* Returns true when this reply is withheld. */
static bool ctl_hold(vfu_ctx_t *c, const char *name, uint32_t cmd, uint8_t *row,
		     const uint8_t *data, uint16_t size, uint64_t addr)
{
	long delay = 0;

	if (cmd != 262 || strcmp(name, "sta_info") || strncmp(scenario, "ctl-", 4))
		return false;
	ctl_queries++;
	if (ctl_queries == 1)
		delay = ctl_case("ctl-slow") ? 2060 : ctl_case("ctl-quiet") ? 1000 :
			ctl_case("ctl-late") || ctl_case("ctl-cross") ? 2600 : -1;
	else if (ctl_queries == 2 && ctl_case("ctl-cross"))
		delay = 900;
	if (!delay)
		return false;
	if (delay < 0) {
		ctl_dropped++;
		ctl_dead = ctl_case("ctl-dead");
		printf("CTL drop dead=%d\n", ctl_dead);
		return true;
	}
	struct held *h = &held[ctl_queries - 1];
	h->at = now_ms() + delay;
	h->quiet = ctl_case("ctl-quiet");
	memcpy(h->row, row, sizeof(h->row));
	memcpy(h->data, data, size);
	h->size = size;
	h->addr = addr;
	printf("CTL hold tag=%u ms=%ld\n", u16le(row + 14), delay);
	return true;
}

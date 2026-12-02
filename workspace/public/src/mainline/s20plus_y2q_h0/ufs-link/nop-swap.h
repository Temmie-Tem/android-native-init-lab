// SPDX-License-Identifier: GPL-2.0-only
/* The restore experiment requires both DMA mappings to remain valid. */
static bool swap_drained(struct y2q_swap *x)
{
	ktime_t until = ktime_add_ms(ktime_get(), 250);
	u32 db;

	for (;;) {
		if (ktime_compare(ktime_get(), until) >= 0 ||
		    !swap_controls(x, 1, true) || !swap_base(x, x->slot.list_dma))
			return false;
		db = readl(x->base + REG_UTP_TRANSFER_REQ_DOOR_BELL);
		if (!db) {
			dma_rmb();
			/* A cleared bit with untouched poisoned DMA is inconclusive. */
			return x->slot.list[8] == OCS_SUCCESS && x->slot.command[512] == 0x20 &&
			       !memchr_inv(x->slot.command + 513, 0, 11);
		}
		if (db != 1)
			return false;
		usleep_range(100, 200);
	}
}

static void y2q_swap_once(struct y2q_swap *x, struct y2q_link_report *r)
{
	struct y2q_nop_slot *s = &x->slot;
	bool on_time;

	r->state = "guard";
	x->hcs = readl(x->base + REG_CONTROLLER_STATUS);
	x->is = readl(x->base + REG_INTERRUPT_STATUS);
	if ((x->hcs != 0x10f && x->hcs != 0xf) || (x->is && x->is != 0x400) ||
	    !s->list || !s->command || !x->original ||
	    !IS_ALIGNED(x->original, PAGE_SIZE) || !IS_ALIGNED(s->list_dma, PAGE_SIZE) ||
	    !IS_ALIGNED(s->command_dma, PAGE_SIZE) || s->list_dma == s->command_dma ||
	    x->original == s->list_dma || x->original == s->command_dma ||
	    !swap_ready(x, x->original, 1, false))
		return;
	r->state = "hold";
	if (!swap_list(x, x->original, s->list_dma, false))
		return;
	y2q_nop_once(x->base, s, r);
	on_time = !strcmp(r->state, "nop-in");
	r->state = "hold";
	if (r->issued && !swap_drained(x))
		return;
	if (!swap_list(x, s->list_dma, x->original, r->issued))
		return;
	if (on_time)
		r->state = "nop-restored";
	else if (r->issued)
		r->state = "unproved-restored";
	else
		r->state = "unsent-restored";
}

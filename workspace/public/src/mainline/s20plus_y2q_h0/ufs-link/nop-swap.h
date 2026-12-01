// SPDX-License-Identifier: GPL-2.0-only
/* Caller exclusively owns this idle HCI and keeps BOTH coherent allocations
 * and their DMA domain alive. The old list is never CPU-dereferenced here. */
struct y2q_swap {
	void __iomem *base;
	dma_addr_t original;
	struct y2q_nop_slot slot;
	u32 hcs, is;
};

static bool swap_base(struct y2q_swap *x, dma_addr_t addr)
{
	return readl(x->base + REG_UTP_TRANSFER_REQ_LIST_BASE_H) == upper_32_bits(addr) &&
	       readl(x->base + REG_UTP_TRANSFER_REQ_LIST_BASE_L) == lower_32_bits(addr);
}

static bool swap_controls(struct y2q_swap *x, unsigned int run, bool issued)
{
	void __iomem *b = x->base;
	u32 status = readl(b + REG_INTERRUPT_STATUS);

	return (status == x->is || (issued && status == (x->is | 1))) &&
	       readl(b + REG_CONTROLLER_ENABLE) == 1 &&
	       readl(b + REG_CONTROLLER_STATUS) == x->hcs &&
	       !readl(b + REG_INTERRUPT_ENABLE) && !readl(b + REG_AUTO_HIBERNATE_IDLE_TIMER) &&
	       !readl(b + REG_UTP_TASK_REQ_LIST_RUN_STOP) && !readl(b + REG_UTP_TASK_REQ_DOOR_BELL) &&
	       readl(b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) == run;
}

/* On any ambiguous write or loss of exclusivity stop at that write, keeping
 * both mappings pinned. A stopped-list readback alone doesn't drain DMA. */
static bool swap_ready(struct y2q_swap *x, dma_addr_t addr, unsigned int run, bool issued)
{
	return swap_controls(x, run, issued) && swap_base(x, addr) &&
	       !readl(x->base + REG_UTP_TRANSFER_REQ_DOOR_BELL);
}

static bool swap_list(struct y2q_swap *x, dma_addr_t from, dma_addr_t to, bool issued)
{
	void __iomem *b = x->base;
	dma_addr_t mixed = (from & ~(dma_addr_t)0xffffffffU) | lower_32_bits(to);

	if (!swap_ready(x, from, 1, issued))
		return false;
	writel(0, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (!swap_ready(x, from, 0, issued))
		return false;
	writel(lower_32_bits(to), b + REG_UTP_TRANSFER_REQ_LIST_BASE_L);
	if (!swap_ready(x, mixed, 0, issued))
		return false;
	writel(upper_32_bits(to), b + REG_UTP_TRANSFER_REQ_LIST_BASE_H);
	if (!swap_ready(x, to, 0, issued))
		return false;
	writel(1, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	return swap_ready(x, to, 1, issued);
}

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

// SPDX-License-Identifier: GPL-2.0-only
/* Exclusive HCI. The original address is opaque to these register helpers. */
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

// SPDX-License-Identifier: GPL-2.0-only
/* Exclusive H0 controller. Never dereference or publish the inherited base.
 * The caller pins the candidate DMA pages and domain throughout this boot. */
#ifndef OWNED_WRITE
#define OWNED_WRITE(val, addr) writel(val, addr)
#endif

enum owned_return { OWNED_PINNED, OWNED_NOP_STOPPED, OWNED_HCE_OFF };

struct y2q_owned {
	struct y2q_swap hci;
	bool consumed;
#ifdef Y2Q_CHECKED_RESET
	bool stuck_hce;
#endif
	enum owned_return disposition;
	u32 version;
};

static bool owned_recovery_ready(const struct y2q_owned *t)
{
	return t->consumed && (t->disposition == OWNED_NOP_STOPPED ||
			       t->disposition == OWNED_HCE_OFF);
}

static bool owned_version(struct y2q_owned *t)
{
	return readl(t->hci.base + REG_UFS_VERSION) == t->version;
}

static bool owned_no_foreign_work(struct y2q_swap *x)
{
	return !readl(x->base + REG_UTP_TASK_REQ_DOOR_BELL) &&
	       !readl(x->base + REG_UTP_TASK_REQ_LIST_RUN_STOP) &&
	       !(readl(x->base + REG_UTP_TRANSFER_REQ_DOOR_BELL) & ~1U) &&
	       swap_base(x, x->slot.list_dma);
}

static void owned_timeout(struct y2q_owned *t, struct y2q_link_report *r)
{
	struct y2q_swap *x = &t->hci;
	void __iomem *b = x->base;
	ktime_t end;

	if (!owned_version(t) || !swap_controls(x, 1, true) || !owned_no_foreign_work(x))
		return;
	writel(0, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (!owned_version(t) || !swap_controls(x, 0, true) || !owned_no_foreign_work(x))
		return;
	end = ktime_add_ms(ktime_get(), 1000);
	OWNED_WRITE(0, b + REG_CONTROLLER_ENABLE);
	for (;;) {
		u32 hce = readl(b + REG_CONTROLLER_ENABLE);

		if (!owned_version(t))
			return;
		if (ktime_compare(ktime_get(), end) >= 0) {
#ifdef Y2Q_CHECKED_RESET
			t->stuck_hce = hce == 1;
#endif
			return;
		}
		if (hce == 0) {
			t->disposition = OWNED_HCE_OFF;
			r->state = "timeout-hce-off";
			return;
		}
		if (hce != 1)
			return;
		usleep_range(100, 200);
	}
}

static void y2q_owned_once(struct y2q_owned *t, struct y2q_link_report *r)
{
	struct y2q_swap *x = &t->hci;
	struct y2q_nop_slot *s = &x->slot;
	void __iomem *b = x->base;
	dma_addr_t old_page;
	ktime_t end;

	if (t->consumed)
		return;
	t->consumed = true;
	t->disposition = OWNED_PINNED;
	r->state = "guard";
	x->hcs = readl(b + REG_CONTROLLER_STATUS);
	x->is = readl(b + REG_INTERRUPT_STATUS);
	/* Snapshot of the opaque 1 KiB aligned UTRL, not a CPU address. */
	x->original = (dma_addr_t)readl(b + REG_UTP_TRANSFER_REQ_LIST_BASE_H) << 32;
	x->original |= readl(b + REG_UTP_TRANSFER_REQ_LIST_BASE_L);
	old_page = x->original & ~(dma_addr_t)(PAGE_SIZE - 1);
	if (!owned_version(t) || (x->hcs != 0xf && x->hcs != 0x10f) ||
	    (x->is && x->is != 0x400) || !x->original || !IS_ALIGNED(x->original, 1024) ||
	    !s->list || !s->command || s->list == s->command ||
	    !IS_ALIGNED(s->list_dma, PAGE_SIZE) || !IS_ALIGNED(s->command_dma, PAGE_SIZE) ||
	    s->list_dma == s->command_dma || s->list_dma == old_page || s->command_dma == old_page ||
	    !swap_ready(x, x->original, 1, false))
		return;
	r->state = "hold";
	if (!swap_list(x, x->original, s->list_dma, false))
		return;
	/* Fixed tag zero, no data segment, PRDT, crypto or interrupt request. */
	memset(s->list, 0, 32);
	s->list[3] = UTP_CMD_TYPE_UFS_STORAGE << 4;
	s->list[8] = OCS_INVALID_COMMAND_STATUS;
	put_unaligned_le64(s->command_dma, s->list + 16);
	put_unaligned_le16(512 / 4, s->list + 24);
	put_unaligned_le16(512 / 4, s->list + 26);
	memset(s->command, 0, 512);
	memset(s->command + 512, 0xff, 512);
	dma_wmb();
	if (!owned_version(t) || !swap_ready(x, s->list_dma, 1, false))
		return;
	end = ktime_add_ms(ktime_get(), 100);
	r->issued = 1;
	OWNED_WRITE(1, b + REG_UTP_TRANSFER_REQ_DOOR_BELL);
	for (;;) {
		u32 db = readl(b + REG_UTP_TRANSFER_REQ_DOOR_BELL);

		if ((db & ~1U) || !owned_version(t) || !swap_controls(x, 1, true) ||
		    !swap_base(x, s->list_dma))
			return;
		if (ktime_compare(ktime_get(), end) >= 0) {
			owned_timeout(t, r);
			return;
		}
		if (!db)
			break;
		usleep_range(20, 40);
	}
	dma_rmb();
	if (s->list[8] != OCS_SUCCESS || s->command[512] != 0x20 ||
	    memchr_inv(s->command + 513, 0, 11) || !swap_ready(x, s->list_dma, 1, true))
		return;
	writel(0, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (owned_version(t) && swap_ready(x, s->list_dma, 0, true)) {
		r->state = "nop-stopped";
		t->disposition = OWNED_NOP_STOPPED;
	}
}

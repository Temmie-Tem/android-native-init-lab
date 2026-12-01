// SPDX-License-Identifier: GPL-2.0-only
#include <linux/dma-mapping.h>
#include <linux/unaligned.h>

/* Slot zero and its command page must belong to the same exclusive DMA owner
 * that published the live list. Only the VM fixture has such an owner. */
struct y2q_nop_slot {
	u8 *list, *command;
	dma_addr_t list_dma, command_dma;
};

struct y2q_link_report {
	const char *state;
	unsigned int issued;
};

static bool y2q_nop_idle(void __iomem *base)
{
	return readl(base + REG_CONTROLLER_ENABLE) == 1 &&
	       readl(base + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) == 1 &&
	       !readl(base + REG_UTP_TASK_REQ_LIST_RUN_STOP) &&
	       !readl(base + REG_UTP_TRANSFER_REQ_DOOR_BELL) &&
	       !readl(base + REG_UTP_TASK_REQ_DOOR_BELL) &&
	       !readl(base + REG_INTERRUPT_ENABLE) &&
	       !readl(base + REG_AUTO_HIBERNATE_IDLE_TIMER);
}

static bool y2q_nop_owner(void __iomem *base, const struct y2q_nop_slot *s)
{
	return s && s->list && s->command && IS_ALIGNED(s->list_dma, 1024) &&
	       IS_ALIGNED(s->command_dma, 128) &&
	       readl(base + REG_UTP_TRANSFER_REQ_LIST_BASE_L) == lower_32_bits(s->list_dma) &&
	       readl(base + REG_UTP_TRANSFER_REQ_LIST_BASE_H) == upper_32_bits(s->list_dma);
}

static void y2q_nop_once(void __iomem *base, const struct y2q_nop_slot *s,
			 struct y2q_link_report *r)
{
	const unsigned int response_offset = 512;
	ktime_t deadline;
	u8 *response;

	r->state = "guard";
	if (!y2q_nop_idle(base))
		return;
	r->state = "list-unowned";
	if (!y2q_nop_owner(base, s))
		return;

	/* Fixed NOP OUT, tag/slot 0, no data segment, PRDT, crypto or interrupt. */
	memset(s->list, 0, 32);
	s->list[3] = UTP_CMD_TYPE_UFS_STORAGE << 4;
	s->list[8] = OCS_INVALID_COMMAND_STATUS;
	put_unaligned_le64(s->command_dma, s->list + 16);
	put_unaligned_le16(response_offset / 4, s->list + 24);
	put_unaligned_le16(response_offset / 4, s->list + 26);
	memset(s->command, 0, response_offset);
	response = s->command + response_offset;
	memset(response, 0xff, response_offset);

	r->state = "guard";
	if (!y2q_nop_idle(base) || !y2q_nop_owner(base, s))
		return;
	dma_wmb();
	deadline = ktime_add_ms(ktime_get(), 100);
	r->issued = 1;
	writel(1, base + REG_UTP_TRANSFER_REQ_DOOR_BELL);
	r->state = "uncertain";
	for (;;) {
		u32 doorbell = readl(base + REG_UTP_TRANSFER_REQ_DOOR_BELL);

		if (ktime_compare(ktime_get(), deadline) >= 0 || doorbell & ~1U)
			return;
		if (!doorbell)
			break;
		usleep_range(20, 40);
	}
	dma_rmb();
	if (!y2q_nop_idle(base) || !y2q_nop_owner(base, s))
		return;
	r->state = "bad-response";
	if (s->list[8] != OCS_SUCCESS || response[0] != 0x20 ||
	    memchr_inv(response + 1, 0, 11))
		return;
	r->state = "nop-in";
}

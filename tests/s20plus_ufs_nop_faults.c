/* Host fixture for the producer's post-doorbell failure paths. */
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
typedef uint32_t u32;
typedef uint8_t u8;
typedef uint64_t dma_addr_t;
typedef unsigned int ktime_t;
#define __iomem
#define IS_ALIGNED(x,a) (!((x) % (a)))
#define lower_32_bits(x) ((u32)(x))
#define upper_32_bits(x) ((u32)((x) >> 32))
#define dma_rmb() ((void)0)
#define dma_wmb() ((void)0)
#define REG_CONTROLLER_ENABLE 0x34
#define REG_INTERRUPT_ENABLE 0x24
#define REG_AUTO_HIBERNATE_IDLE_TIMER 0x18
#define REG_UTP_TRANSFER_REQ_LIST_BASE_L 0x50
#define REG_UTP_TRANSFER_REQ_LIST_BASE_H 0x54
#define REG_UTP_TRANSFER_REQ_DOOR_BELL 0x58
#define REG_UTP_TRANSFER_REQ_LIST_RUN_STOP 0x60
#define REG_UTP_TASK_REQ_DOOR_BELL 0x78
#define REG_UTP_TASK_REQ_LIST_RUN_STOP 0x80
#define OCS_SUCCESS 0
#define OCS_INVALID_COMMAND_STATUS 15
#define UTP_CMD_TYPE_UFS_STORAGE 1

static u32 regs[64], rings, elapsed;
static u8 list[4096], command[4096];
static const char *fault;
static u32 readl(const void *p) { return *(const u32 *)p; }
static ktime_t ktime_get(void) { return elapsed; }
static ktime_t ktime_add_ms(ktime_t t, unsigned int ms) { return t + ms; }
static int ktime_compare(ktime_t a, ktime_t b) { return (a > b) - (a < b); }
static void usleep_range(int lo, int hi) { assert(lo <= hi); ++elapsed; }
static void put_unaligned_le16(uint16_t x, void *p) { memcpy(p, &x, 2); }
static void put_unaligned_le64(uint64_t x, void *p) { memcpy(p, &x, 8); }
static const void *memchr_inv(const void *p, int c, size_t n)
{
	const u8 *b = p;
	for (size_t i = 0; i < n; i++)
		if (b[i] != c)
			return b+i;
	return NULL;
}
static void writel(u32 v, void *p)
{
	assert(p == &regs[REG_UTP_TRANSFER_REQ_DOOR_BELL / 4] && v == 1 && rings == 0);
	++rings;
	assert(list[3] == 16 && list[8] == 15 && !list[28] && !list[29]);
	assert(!memchr_inv(command, 0, 512) && !memchr_inv(command + 512, 255, 512));
	if (!strcmp(fault, "outstanding")) {
		*(u32 *)p = 1;
		return;
	}
	list[8] = !strcmp(fault, "ocs") ? 1 : 0;
	if (strcmp(fault, "untouched")) {
		memset(command + 512, 0, 12);
		command[512] = !strcmp(fault, "type") ? 0x21 : 0x20;
		command[515] = !strcmp(fault, "tag");
		command[518] = !strcmp(fault, "response");
		command[523] = !strcmp(fault, "has-data");
	}
	if (!strcmp(fault, "run-changed"))
		regs[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = 0;
	if (!strcmp(fault, "late"))
		elapsed = 100;
}
#include "nop.h"

int main(int argc, char **argv)
{
	assert(argc == 3);
	fault = argv[1];
	struct y2q_nop_slot s = {list, command, 0x1000, 0x2000};
	struct y2q_link_report r = {};
	regs[REG_CONTROLLER_ENABLE / 4] = regs[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = 1;
	regs[REG_UTP_TRANSFER_REQ_LIST_BASE_L / 4] = s.list_dma;
	y2q_nop_once(regs, &s, &r);
	assert(rings == 1 && r.issued == 1 && !strcmp(r.state, argv[2]));
	printf("%s %s %u\n", fault, r.state, rings);
}

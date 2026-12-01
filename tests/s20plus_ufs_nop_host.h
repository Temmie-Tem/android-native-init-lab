/* Userspace stand-ins for the ARM64 UFS protocol fault fixtures. */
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

/* Host-only tests of the platform driver's DMA admission and shutdown callback. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <setjmp.h>
typedef unsigned int u32;
#define __iomem
#define PAGE_SIZE 4096
#define GFP_KERNEL 0
#define REG_CONTROLLER_STATUS 0x30
#define REG_UFS_VERSION 8
#define DMA_BIT_MASK(n) ((1ULL << (n))-1)
enum { SYSTEM_RUNNING, SYSTEM_RESTART };
static int system_state;
struct iommu_domain { bool translated; };
struct device { int lock; };
struct platform_device { struct device dev; };
struct y2q_nop_slot { void *list, *command; unsigned long list_dma, command_dma; };
struct y2q_owned {
	u32 version;
	bool consumed, ready;
	struct { void *base; struct y2q_nop_slot slot; } hci;
};
struct report { const char *state; };
static struct report y2q_report;
static struct iommu_domain domain, other;
static unsigned char mem[2][PAGE_SIZE];
static u32 regs[16], lookups, allocations, attempts;
static bool idle=true, parked, orderly_return;
static jmp_buf park;
static const char *scenario;
static bool is(const char *s) { return strcmp(scenario,s)==0; }
static struct iommu_domain *iommu_get_domain_for_dev(struct device *dev)
{
	assert(dev->lock); lookups++;
	if (is("absent")) return NULL;
	return is("domain-changed") && lookups==2 ? &other : &domain;
}
static bool iommu_is_dma_domain(struct iommu_domain *d) { return d->translated; }
static void device_lock_assert(struct device *d) { assert(d->lock); }
static int dma_set_mask_and_coherent(struct device *d,unsigned long long mask)
{
	assert(d->lock && mask==0xffffffff); return is("mask");
}
static void *dmam_alloc_coherent(struct device *dev,int size,unsigned long *dma,int flags)
{
	assert(dev->lock && size==PAGE_SIZE && flags==0 && allocations<2);
	allocations++;
	*dma=allocations*PAGE_SIZE;
	return is("alloc-fail") && allocations==2 ? NULL : mem[allocations-1];
}
static u32 readl(const void *p) { return *(const u32 *)p; }
static bool y2q_nop_idle(void *base) { assert(base==regs);return idle; }
static void y2q_owned_once(struct y2q_owned *t,struct report *r)
{
	assert(t->hci.base==regs && t->hci.slot.list==mem[0] && t->hci.slot.command==mem[1]);
	attempts++; t->consumed=true; t->ready=!is("hold"); r->state=t->ready?"nop-stopped":"hold";
}
static bool owned_recovery_ready(struct y2q_owned *t) { return t->consumed && t->ready; }
#define dev_err(dev, msg) ((void) (dev))
static void msleep(int ms) { assert(ms==1000); parked=true; longjmp(park,1); }
#include "board-nop-owned.h"

int main(int argc,char **argv)
{
	assert(argc==2); scenario=argv[1];
	struct platform_device p={.dev.lock=1};
	idle=!is("busy"); system_state=is("shutdown") ? SYSTEM_RESTART : SYSTEM_RUNNING;
	domain.translated=!is("identity");
	regs[REG_UFS_VERSION/4]=is("version") ? 0 : 0x300;
	regs[REG_CONTROLLER_STATUS/4]=0x10f;
	y2q_board_nop(&p.dev,regs);
	assert(attempts==(unsigned)(is("ok") || is("hold")));
	if (!setjmp(park)) { y2q_owned_shutdown(&p); orderly_return=true; }
	assert(parked==is("hold") && orderly_return!=parked);
	printf("%s attempts=%u allocations=%u parked=%u\n", scenario,attempts,allocations,parked);
}

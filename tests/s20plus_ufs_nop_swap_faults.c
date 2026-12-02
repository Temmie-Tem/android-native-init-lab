/* Same queue transaction as the guest with a deterministic delayed DMA engine.
 * Descriptor completion is written to the current list at sendback. */
#include "s20plus_ufs_nop_host.h"
#define PAGE_SIZE 4096
#define REG_INTERRUPT_STATUS 0x20
#define REG_CONTROLLER_STATUS 0x30
#define OLD 0x100001000ULL
#define NEW 0x200003000ULL
#define CMD 0x200005000ULL
#define RUN REG_UTP_TRANSFER_REQ_LIST_RUN_STOP
#define DB REG_UTP_TRANSFER_REQ_DOOR_BELL
#define TDB REG_UTP_TASK_REQ_DOOR_BELL
#define LO REG_UTP_TRANSFER_REQ_LIST_BASE_L
#define HI REG_UTP_TRANSFER_REQ_LIST_BASE_H

static u32 regs[64], offsets[12], count, rings, elapsed, completion_ms, sendbacks;
static u8 old_page[PAGE_SIZE], new_page[PAGE_SIZE], command[PAGE_SIZE];
static bool pending;
static const char *fault;
static bool is(const char *s) { return strcmp(fault, s) == 0; }
static dma_addr_t active(void) { return ((dma_addr_t)regs[HI/4] << 32) | regs[LO/4]; }
static void progress(void)
{
	if (!pending || elapsed < completion_ms)
		return;
	assert(active() == NEW && regs[RUN/4] == 1);
	new_page[8] = is("ocs") ? 1 : OCS_SUCCESS;
	memset(command + 512, 0, 12);
	command[512] = is("wrong-type") ? 0x21 : 0x20;
	regs[DB/4] = 0;
	pending = false;
	++sendbacks;
}
static u32 readl(const void *p) { progress(); return *(const u32 *)p; }
static ktime_t ktime_get(void) { return elapsed; }
static ktime_t ktime_add_ms(ktime_t t, unsigned int ms) { return t + ms; }
static int ktime_compare(ktime_t a, ktime_t b) { return (a > b) - (a < b); }
static void usleep_range(int lo, int hi) { assert(hi >= lo); ++elapsed; progress(); }

static void writel(u32 value, void *p)
{
	unsigned int reg = (u32 *)p - regs;
	assert(count < sizeof(offsets)/sizeof(offsets[0]));
	offsets[count++] = reg*4;
	if (reg == RUN/4) {
		assert(value <= 1 && !pending && !regs[DB/4] && !regs[TDB/4]);
		if (count == 1 && is("stop-stuck"))
			return;
		if (count == 9 && is("resume-stuck"))
			return;
	} else if (reg == LO/4 || reg == HI/4) {
		assert(!regs[RUN/4] && !regs[DB/4] && !regs[TDB/4] && !pending);
		if ((count == 3 && is("base-stuck")) || (count == 7 && is("restore-stuck")))
			return;
	} else {
		assert(reg == DB/4 && value == 1 && rings == 0);
		assert(active() == NEW && regs[RUN/4] == 1);
		assert(new_page[3] == 0x10 && new_page[8] == 0x0f);
		assert(!new_page[28] && !new_page[29] && !memchr_inv(command, 0, 512));
		++rings;
		pending = true;
	}
	regs[reg] = value;
	if (count == 1 && is("task-after-stop"))
		regs[TDB/4] = 1;
	if (count == 5 && is("foreign-bit"))
		regs[DB/4] |= 2;
	if (count == 5 && is("link-changed"))
		regs[REG_CONTROLLER_STATUS/4] = 8;
	if (count == 5 && is("false-clear"))
		regs[DB/4] = 0;  /* DMA still in flight; response/OCS remain poisoned. */
}

#include "nop.h"
#include "nop-list.h"
#include "nop-swap.h"

int main(int argc, char **argv)
{
	assert(argc == 5);
	fault = argv[1];
	struct y2q_swap x = { .base = regs, .original = OLD,
		.slot = {new_page, command, NEW, CMD} };
	struct y2q_link_report r = {};
	regs[REG_CONTROLLER_ENABLE/4] = regs[RUN/4] = 1;
	regs[REG_CONTROLLER_STATUS/4] = 0x10f;
	regs[REG_INTERRUPT_STATUS/4] = 0x400;
	regs[LO/4] = lower_32_bits(OLD);
	regs[HI/4] = upper_32_bits(OLD);
	memset(old_page, 0x5a, sizeof(old_page));
	completion_ms = is("late") ? 180 : 1;
	if (is("pending") || is("false-clear") || is("foreign-bit") || is("link-changed"))
		completion_ms = 400;
	if (is("never-completes")) completion_ms = UINT32_MAX;
	if (is("busy")) regs[DB/4] = 4;
	if (is("task-busy")) regs[TDB/4] = 1;
	if (is("wrong-original")) x.original += PAGE_SIZE;
	if (is("alias")) x.slot.command_dma = OLD;
	if (is("initial-error")) regs[REG_INTERRUPT_STATUS/4] |= 4;
	y2q_swap_once(&x, &r);
	assert(!strcmp(r.state, argv[2]) && r.issued == rings);
	assert(rings == (unsigned int)(argv[3][0]-'0') && count == (unsigned int)(argv[4][0]-'0'));
	const u32 sequence[] = {RUN,LO,HI,RUN,DB,RUN,LO,HI,RUN};
	assert(!memcmp(sequence, offsets, count*sizeof(u32)));
	assert(!memchr_inv(old_page, 0x5a, sizeof(old_page)));
	if (strstr(r.state, "restored"))
		assert(active() == OLD && regs[RUN/4] && !pending && !regs[DB/4] && sendbacks == 1);
	if (pending)
		assert(active() == NEW && regs[RUN/4] && sendbacks == 0);
	printf("%s %s issued=%u writes=%u pending=%u time_ms=%u", fault, r.state, rings, count, pending, elapsed);
	if (is("pending") || is("never-completes")) {
		assert(elapsed == 350 && pending && count == 5);
		elapsed = 500;
		progress();
		assert(active() == NEW && !memchr_inv(old_page, 0x5a, sizeof(old_page)));
		assert(pending == is("never-completes") && sendbacks == (unsigned int)!pending);
		printf(" at500_pending=%u at500_sendbacks=%u", pending, sendbacks);
	}
	putchar('\n');
}

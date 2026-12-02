/* Deterministic UFS model with separately timed NOP sendback and HCE disable.
 * Calling the return observer never changes the hardware or frees mappings. */
#include "s20plus_ufs_nop_host.h"
#include <stdlib.h>
#define PAGE_SIZE 4096
#define REG_UFS_VERSION 0x08
#define REG_INTERRUPT_STATUS 0x20
#define REG_CONTROLLER_STATUS 0x30
#define RUN REG_UTP_TRANSFER_REQ_LIST_RUN_STOP
#define DB REG_UTP_TRANSFER_REQ_DOOR_BELL
#define TDB REG_UTP_TASK_REQ_DOOR_BELL
#define LO REG_UTP_TRANSFER_REQ_LIST_BASE_L
#define HI REG_UTP_TRANSFER_REQ_LIST_BASE_H
#define HCE REG_CONTROLLER_ENABLE
#define OLD 0x100001400ULL
#define NEW 0x200003000ULL
#define CMD 0x200005000ULL

static u32 regs[64], writes[8], count, elapsed, issued, sends, zero_reads, disables;
static u32 finish_at = 3, disable_at = UINT32_MAX;
static bool pending;
static u8 list[PAGE_SIZE], cmd[PAGE_SIZE], canary[PAGE_SIZE];
static const char *scenario;
static bool is(const char *s) { return !strcmp(scenario, s); }
static dma_addr_t base_addr(void) { return ((dma_addr_t)regs[HI/4] << 32) | regs[LO/4]; }

static void progress(void)
{
	if (disables && elapsed >= disable_at) {
		regs[HCE/4] = 0;
		pending = false;  /* Explicit model assumption of acknowledged hardware abort. */
	}
	if (pending && elapsed >= finish_at) {
		assert(base_addr() == NEW);
		list[8] = is("ocs") ? 1 : OCS_SUCCESS;
		memset(cmd + 512, 0, 12);
		cmd[512] = 0x20;
		cmd[515] = is("tag");
		if (is("stale")) list[8] = OCS_INVALID_COMMAND_STATUS;
		regs[DB/4] = 0;
		pending = false;
		sends++;
	}
}
static u32 readl(const void *p)
{
	progress();
	u32 value = *(const u32 *)p;
	if (disables && p == &regs[HCE/4]) {
		if (is("invalid-hce")) return UINT32_MAX;
		if (!value) zero_reads++;
	}
	if (disables && p == &regs[REG_UFS_VERSION/4] && (is("lost-mmio") || is("mmio-all-zero"))) return 0;
	return value;
}
static ktime_t ktime_get(void) { return elapsed; }
static ktime_t ktime_add_ms(ktime_t t, unsigned int ms) { return t+ms; }
static int ktime_compare(ktime_t a, ktime_t b) { return (a>b)-(a<b); }
static void usleep_range(int lo, int hi) { assert(hi>=lo); elapsed++; progress(); }

static void writel(u32 v, void *p)
{
	unsigned int off = (unsigned int)((u32 *)p-regs)*4;
	assert(count < 7);
	writes[count++] = off;
	switch (off) {
	case RUN:
		assert(v <= 1 && !regs[TDB/4]);
		if (count == 1) assert(!regs[DB/4] && !v && base_addr() == OLD);
		else if (count == 4) assert(v && base_addr() == NEW);
		else assert(count == 6 && !v && base_addr() == NEW);
		if ((count == 1 && is("initial-stop-stuck")) ||
		    (count == 6 && (is("candidate-stop-stuck") || is("timeout-run-stuck")))) return;
		break;
	case LO:
	case HI:
		assert(!regs[RUN/4] && !pending && !regs[DB/4] && !regs[TDB/4]);
		assert(v == (off == LO ? lower_32_bits(NEW) : upper_32_bits(NEW)));
		if (is("base-stuck") && off == HI) return;
		break;
	case DB:
		assert(v == 1 && issued == 0 && base_addr() == NEW && regs[RUN/4] == 1);
		issued++;
		assert(list[3] == 16 && list[8] == 15 && !list[28] && !list[29]);
		assert(!memchr_inv(cmd, 0, 512) && !memchr_inv(cmd+512, 255, 512));
		pending = true;
		if (is("foreign-dbr")) v |= 2;
		if (is("link-change")) regs[REG_CONTROLLER_STATUS/4] = 8;
		break;
	case HCE:
		assert(!v && !regs[RUN/4] && base_addr() == NEW && elapsed >= 100 && disables == 0);
		disables++;
		if (is("mmio-all-zero")) { disable_at = elapsed; return; }
		if (is("deadline-hce")) disable_at = elapsed+1000;
		else if (is("last-tick")) disable_at = elapsed+999;
		else if (!is("stuck") && !is("stuck-sendback")) disable_at = elapsed+2;
		return;
	default: abort();
	}
	regs[off/4] = v;
}

#include "nop.h"
#include "nop-list.h"
#include "nop-owned.h"

int main(int argc, char **argv)
{
	assert(argc == 6);
	scenario = argv[1];
	struct y2q_owned t = { .version=0x300,
		.hci = { .base=regs, .slot={list,cmd,NEW,CMD} } };
	struct y2q_link_report r = {};
	regs[REG_UFS_VERSION/4] = 0x300;
	regs[REG_CONTROLLER_STATUS/4] = 0x10f;
	regs[REG_INTERRUPT_STATUS/4] = 0x400;
	regs[HCE/4] = regs[RUN/4] = 1;
	regs[LO/4] = lower_32_bits(OLD); regs[HI/4] = upper_32_bits(OLD);
	memset(canary, 0x5a, sizeof(canary));
	if (is("busy")) regs[DB/4] = 1;
	if (is("task")) regs[TDB/4] = 1;
	if (is("alias")) t.hci.slot.command_dma = OLD & ~4095ULL;
	if (is("wrong-version")) regs[REG_UFS_VERSION/4] = 0;
	if (!strcmp(argv[2], "timeout-hce-off") || is("stuck") || is("stuck-sendback") ||
	    is("timeout-run-stuck") || is("mmio-all-zero") || is("lost-mmio") || is("invalid-hce") || is("deadline-hce")) finish_at = UINT32_MAX;
	if (is("late-clear")) finish_at = 100; /* DBR=0 at the NOP deadline. */
	if (is("stuck-sendback")) finish_at = 2000;

	assert(!owned_recovery_ready(&t));
	y2q_owned_once(&t, &r);
#ifdef Y2Q_CHECKED_RESET
	assert(t.stuck_hce == (is("stuck") || is("stuck-sendback")));
#endif
	assert(!strcmp(r.state,argv[2]) && issued == r.issued && issued == (unsigned)atoi(argv[3]));
	assert(count == (unsigned)atoi(argv[4]) && owned_recovery_ready(&t) == (bool)atoi(argv[5]));
	const u32 allowed[] = {RUN, LO, HI, RUN, DB, RUN, HCE};
	assert(!memcmp(writes,allowed,count*sizeof(u32)));
	if (owned_recovery_ready(&t)) {
		assert(!regs[RUN/4] && base_addr() == NEW && !pending);
		if (t.disposition == OWNED_HCE_OFF)
			assert(zero_reads && disables && !regs[HCE/4] && elapsed < 1100);
		else
			assert(sends == 1 && !disables && regs[HCE/4] == 1);
	}
	unsigned int before = count;
	bool ready = owned_recovery_ready(&t);
	if (is("stuck") || is("stuck-sendback")) {
		assert(elapsed == 1100 && pending && !zero_reads && !ready);
		elapsed = 2000; progress();
		assert(base_addr()==NEW && (pending == is("stuck")));
	}
	y2q_owned_once(&t,&r); /* Same boot cannot retry, even after a late writeback. */
	assert(before == count && ready == owned_recovery_ready(&t) && !memchr_inv(canary, 0x5a, PAGE_SIZE));
	printf("%s %s issued=%u writes=%u zero_reads=%u return=%u pending=%u sendbacks=%u\n",
	       scenario,r.state,issued,count,zero_reads,ready,pending,sends);
}

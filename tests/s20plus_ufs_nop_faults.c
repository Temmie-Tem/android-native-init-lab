/* Host fixture for the producer's post-doorbell failure paths. */
#include "s20plus_ufs_nop_host.h"
static u32 regs[64], rings, elapsed;
static u8 list[4096], command[4096];
static const char *fault;
static u32 readl(const void *p) { return *(const u32 *)p; }
static ktime_t ktime_get(void) { return elapsed; }
static ktime_t ktime_add_ms(ktime_t t, unsigned int ms) { return t + ms; }
static int ktime_compare(ktime_t a, ktime_t b) { return (a > b) - (a < b); }
static void usleep_range(int lo, int hi) { assert(lo <= hi); ++elapsed; }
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

// SPDX-License-Identifier: GPL-2.0-only
/* Host model for the exact platform resource gates and UIC register algorithm. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t u32;
#define __iomem
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define IS_ERR(p) ((p) == NULL)
enum {
	REG_UFS_VERSION = 8, REG_INTERRUPT_STATUS = 0x20, REG_INTERRUPT_ENABLE = 0x24,
	REG_CONTROLLER_STATUS = 0x30, REG_CONTROLLER_ENABLE = 0x34,
	REG_UTP_TRANSFER_REQ_DOOR_BELL = 0x58, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP = 0x60,
	REG_UTP_TASK_REQ_DOOR_BELL = 0x78, REG_UTP_TASK_REQ_LIST_RUN_STOP = 0x80,
	REG_UIC_COMMAND = 0x90, REG_UIC_COMMAND_ARG_1 = 0x94, REG_UIC_COMMAND_ARG_2 = 0x98,
	REG_UIC_COMMAND_ARG_3 = 0x9c, UIC_CMD_DME_LINK_STARTUP = 0x16, UIC_LINK_STARTUP = 0x100,
	UIC_ERROR = 4, UIC_COMMAND_COMPL = 0x400, UIC_COMMAND_READY = 8, DEVICE_PRESENT = 1,
	HOST_ERROR_INDICATOR = 0x10, DEVICE_ERROR_INDICATOR = 0x20, IORESOURCE_MEM = 1,
};
#include "link.h"
static const char *scenario;
static unsigned int writes, supplies, clocks;
static u32 regfile[64];
#ifdef Y2Q_TEST_BUSY_REPORT
/* Numeric addresses in bus inspection order, independent of the candidate's table. */
static const unsigned int preflight_reads[] = {0x34, 0x24, 0x58, 0x78, 0x60, 0x80};
static const u32 sample_values[] = {0x80000001, 0xfedcba98, 0x80000000, 1, 0xffffffff};
static unsigned int read_count;
#endif
static struct y2q_link_report y2q_report;
struct device { int pm_domain; };
struct platform_device { struct device dev; };
struct resource { unsigned int start, size; };
struct regulator { int unused; };
struct clk { int unused; };
static int is(const char *name) { return strcmp(scenario, name) == 0; }
static struct resource *platform_get_resource(struct platform_device *p, int type, int i)
{
	static struct resource r = {0x1d84000, 0x3000};
	assert(p && type == IORESOURCE_MEM && !i);
	return is("resource") ? NULL : &r;
}
#define resource_size(r) ((r)->size)
static int pm_runtime_resume_and_get(struct device *d) { return !d || is("pm") ? -1 : 0; }
static struct regulator *devm_regulator_get_optional(struct device *d, const char *name)
{
	static struct regulator r;
	const char *expected[] = {"vcc","vccq","vccq2"};
	assert(d && supplies < ARRAY_SIZE(expected) && !strcmp(name,expected[supplies++]));
	return &r;
}
static int regulator_enable(struct regulator *r) { assert(r); return is("rail") ? -1 : 0; }
static struct clk *devm_clk_get(struct device *d, const char *name)
{
	static struct clk c;
	const char *expected[] = {"core_clk","bus_aggr_clk","iface_clk","core_clk_unipro","ref_clk",
				  "tx_lane0_sync_clk","rx_lane0_sync_clk","rx_lane1_sync_clk"};
	assert(d && clocks < ARRAY_SIZE(expected) && !strcmp(name,expected[clocks++]));
	return &c;
}
static int clk_prepare_enable(struct clk *c) { assert(c); return is("clocks") ? -1 : 0; }
static void *devm_ioremap_resource(struct device *d, struct resource *r)
{
	assert(d && r && supplies == 3 && clocks == 8);
	return is("map") ? NULL : regfile;
}
static u32 readl(void *p) { return *(u32 *)p; }
static u32 model_read(void *ctx, unsigned int reg)
{
	static unsigned int polls;
	assert(ctx == regfile);
#ifdef Y2Q_TEST_BUSY_REPORT
	if (is("mask")) {
		if (read_count < ARRAY_SIZE(preflight_reads))
			assert(reg == preflight_reads[read_count]);
		read_count++;
	}
#endif
	if (writes == 4 && reg == REG_INTERRUPT_STATUS && is("delayed-uic") && !polls++)
		return UIC_ERROR;
	return regfile[reg/4];
}
static void model_write(void *ctx, unsigned int reg, u32 value)
{
	const unsigned int expected[] = {0x94,0x98,0x9c,0x90};
	assert(ctx == regfile && writes < ARRAY_SIZE(expected) && reg == expected[writes++]);
	if (reg != REG_UIC_COMMAND) {
		assert(value == 0);
		return;
	}
	assert(value == 0x16);
	u32 interrupt = UIC_COMMAND_COMPL;
	if (is("timeout")) interrupt = UIC_LINK_STARTUP;
	if (is("uic-timeout")) interrupt = UIC_ERROR;
	if (is("error")) interrupt = 0x800;
	if (is("linked-with-uic-error") || is("uic-result")) interrupt |= UIC_ERROR;
	regfile[REG_INTERRUPT_STATUS/4] = interrupt;
	regfile[REG_UIC_COMMAND_ARG_2/4] = (is("result") || is("uic-result")) ? 5 : 0;
	regfile[REG_CONTROLLER_STATUS/4] = is("no-device") ? 8 : is("hcs-after") ? UINT32_MAX : 15;
}
static void pause_model(void) { }
static void y2q_hci_link(void *base)
{
	struct y2q_hci io = {base, model_read, model_write, pause_model};
	y2q_link_once(&io,&y2q_report);
}
#include "warm.inc"
int main(int argc, char **argv)
{
	assert(argc >= 2); scenario = argv[1];
#ifdef Y2Q_TEST_BUSY_REPORT
	unsigned int expected_reads = 0;
	if (is("mask")) {
		assert(argc == 3);
		unsigned long mask = strtoul(argv[2], NULL, 10);
		assert(mask < (1U << ARRAY_SIZE(sample_values)));
		for (unsigned int i = 0; i < ARRAY_SIZE(sample_values); i++) {
			if (mask & (1U << i)) {
				regfile[preflight_reads[i + 1] / 4] = sample_values[i];
				if (!expected_reads)
					expected_reads = i + 2; /* HCE, then through first busy read */
			}
		}
	} else
#endif
		assert(argc == 2);
	struct platform_device p = {{!is("domain")}};
	regfile[REG_UFS_VERSION/4] = is("version") ? UINT32_MAX : 0x310;
	regfile[REG_CONTROLLER_ENABLE/4] = !is("hce-off");
	if (is("busy")) regfile[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP/4] = 1;
	regfile[REG_CONTROLLER_STATUS/4] = is("present") ? 9 : is("not-ready") ? 0 : is("hcs-error") ? UINT32_MAX : 8;
	regfile[REG_INTERRUPT_STATUS/4] = is("stale") ? 0x400 : 0;
	y2q_warm_link(&p);
	assert(writes == 4 * y2q_report.sent);
	printf("%s %u %08x %08x %02x %08x", y2q_report.state, y2q_report.sent,
		y2q_report.before,y2q_report.interrupt,y2q_report.code,y2q_report.after);
#ifdef Y2Q_TEST_BUSY_REPORT
	if (expected_reads) {
		assert(read_count == expected_reads && writes == 0 && y2q_report.sent == 0);
		assert(y2q_report.busy_name && y2q_report.busy_value);
	}
	if (y2q_report.busy_name)
		printf(" busy=%s:%08x", y2q_report.busy_name, y2q_report.busy_value);
#endif
	putchar('\n');
}

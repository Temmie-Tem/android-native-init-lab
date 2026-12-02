/* H0 virtual SM8250 observer; the only accepted MMIO write is EXT_READL. */
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t u32;
typedef uint8_t u8;
#define __iomem
static u32 core[0x1100/4], owner[512], obs[8];
static u8 bytes[256];
static unsigned int writes, polls, reg, width, reads, keys_seen;
static const char *fault;
static int is(const char *f) { return strcmp(fault, f) == 0; }
static void writel(u32 value, void *port)
{
	assert(port == obs && value >> 27 == 1 && !(value & 0x07fff008));
	reg = value >> 4 & 255; width = (value & 7)+1;
	if (reg == 0x40 || reg == 0x44 || reg == 0x48) {
		keys_seen++;
		assert(width == 4);
	} else {
		assert(width==1 && (reg==1 || reg==5 || reg==0xc0 || reg==0xc2 ||
				    reg==0xc5 || reg==0xc7 || reg==0xca));
	}
	polls=0; writes++;
}
static u32 readl(const void *p)
{
	if (p == obs+2) {
		polls++;
		if (is("timeout")) return 0;
		if (is("denied")) return 5;
		if (is("dropped")) return 9;
		if (is("failure")) return 3;
		return polls > 1;
	}
	if (p == obs+6) {
		u32 result=0;
		assert(polls>=2);
		for (unsigned i=0; i<width; i++) result |= (u32)bytes[reg+i]<<(8*i);
		reads++;
		return is("changed") && keys_seen==6 ? result^1 : result;
	}
	return *(const u32 *)p;
}
static void udelay(int usec) { assert(usec==1); }
#include "pon-read.h"

int main(int argc, char **argv)
{
	assert(argc==2); fault=argv[1];
	core[0]=is("wrong-version") ? 0x70000000 : 0x50000000;
	core[1]=is("bad-count") ? 513 : 8;
	core[0x900/4+3]=8<<8; owner[3]=is("other-owner") ? 1 : 0;
	if (is("duplicate")) core[0x900/4+7]=8<<8;
	int index=y2q_pon_apid(core,owner);
	if (is("wrong-version") || is("bad-count") || is("other-owner") || is("duplicate")) {
		assert(index<0 && writes==0); return 0;
	}
	assert(index==3);
	bytes[5]=is("foreign-subtype") ? 5 : 4;
	bytes[0x4a]=is("warm") ? 1 : 8; bytes[0x4b]=128;
	struct y2q_pon_image snap={0};
	int err=y2q_pon_sample(obs,&snap);
	if (is("warm") || is("dvdd")) {
		assert(err==0 && writes==13 && reads==13);
		assert(snap.key[10]==bytes[0x4a] && snap.key[11]==128);
	} else {
		assert(err!=0);
		if (is("changed")) assert(writes==13);
		else if (is("foreign-subtype")) assert(writes==2);
		else assert(writes==1 && !reads);
	}
	printf("%s %d %u\n", fault,err,writes);
	return 0;
}

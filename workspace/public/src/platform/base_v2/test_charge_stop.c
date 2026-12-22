/* Build with -I pointing at the opt-in build's rendered BV21 files. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "meter.h"
#include "pc_power_calibration.h"
#include <battery.inc>

static struct { int armed, done; } owner={1,0}, *life=&owner;
static uint64_t now;
static int guardian_alive(void) { return 1; }
static int within_limits(const struct meter *m, uint64_t *t) { *t=now; return !!m; }
static int fresh(uint64_t t, uint64_t end, uint64_t limit)
{
    return t && end>=t && end-t<limit;
}

static struct {
    uint8_t mode, prot, ok, input, rev;
    int calls, writes, fail, mismatch, delay, log_fail, show;
} bus;

static int mx_raw_read(uint8_t addr, uint8_t reg, uint8_t *out, uint16_t n)
{
    assert(n==1);
    if (++bus.calls==bus.fail) return -1;
    if (addr==0x66) {
        assert(reg<=1);
        *out=reg ? bus.rev : 0x15;
        return 0;
    }
    assert(addr==0x69);
    switch (reg) {
    case 0xb2: *out=bus.ok; break;
    case 0xb3: *out=bus.input; break;
    case 0xbd: *out=bus.prot; break;
    case 0xb7:
        now+=bus.delay;
        *out=bus.mode^(bus.writes ? bus.mismatch : 0);
        break;
    default: assert(0);
    }
    return 0;
}

static int mx_raw_write(uint8_t addr, const uint8_t *p, uint16_t n)
{
    assert(addr==0x69 && n==2 && p[0]==0xb7);
    assert((bus.mode==4 && p[1]==5) || (bus.mode==5 && p[1]==4));
    bus.writes++;
    bus.mode=p[1]; /* Even a lost ACK can have changed hardware. */
    return ++bus.calls==bus.fail ? -1 : 0;
}

static int charge_log(const char *line, size_t len)
{
    assert(len==strlen(line) && strstr(line,"soc256=") && strstr(line,"b2="));
    if (bus.show) fputs(line,stdout);
    return !bus.log_fail;
}

#define CHARGE_MODEL
#include "charge_stop.inc"

static struct charge_state state;
static struct sample row;
static struct meter meter;
static void reset(unsigned mode)
{
    state=(struct charge_state){0};
    bus=(typeof(bus)){.mode=mode,.prot=0x6c,.ok=0x5c,.input=0x60,.rev=2};
    now=60000;
    row=(struct sample){.seq=1,.boot_ms=now,.gauge_ms=now,.battery_mc=30000,
        .cpu_mc=37000,.skin_mc=-1,.voltage_uv=4000000,.charger_detail=0x31};
}

static int step(unsigned raw, int trial)
{
    row.soc=raw/256;
    return charge_step(&state,&meter,&row,raw,trial,80,75);
}

static void next(void)
{
    row.seq++;
    now+=30000;
    row.boot_ms=row.gauge_ms=now;
    row.elapsed_ms+=30000;
}

int main(void)
{
    for (int i=0;i<256;i++) {
        reset(i);
        int allowed=i==4 || i==5;
        assert(step((i==4?75:80)*256,0)==allowed && bus.writes==allowed);
        reset(5);
        bus.prot=i;
        assert(step(80*256,0)==((i&12)==12) && bus.writes==((i&12)==12));
        if (i) {
            reset(5);
            bus.mismatch=i;
            assert(!step(80*256,0) && bus.writes==1);
            assert(!step(80*256,0) && bus.calls==8);
        }
    }
    for (int i=1;i<=8;i++) {
        reset(5);
        bus.fail=i;
        assert(!step(80*256,0) && bus.calls==i && bus.writes==(i>=7));
        assert(!step(80*256,0) && bus.calls==i);
    }
    reset(5);
    assert(step(80*256-1,0) && bus.writes==0);
    next(); assert(step(80*256,0) && bus.mode==4);
    next(); assert(step(90*256,0) && bus.writes==1);
    next(); assert(step(75*256+1,0) && bus.writes==1);
    next(); assert(step(75*256,0) && bus.mode==5 && bus.writes==2);
    next(); assert(step(74*256,0) && bus.writes==2);
    reset(5); row.soc=70;
    assert(charge_step(&state,&meter,&row,70*256,0,70,65) && bus.mode==4);
    reset(4);
    assert(!charge_step(&state,&meter,&row,0,0,75,75) && !bus.calls);
    reset(5); assert(!charge_step(&state,&meter,NULL,0,0,80,75) && !bus.calls);
    reset(5); assert(!step(65535,0) && !bus.calls);
    reset(5); row.gauge_ms=0; assert(!step(22000,0) && !bus.calls);
    reset(5); row.gauge_ms-=5000; assert(!step(22000,0) && !bus.calls);
    reset(5); row.gauge_ms++; assert(!step(22000,0) && !bus.calls);
    reset(5); row.gauge_ms-=4999; bus.delay=1; assert(!step(22000,0) && !bus.writes);
    reset(5); bus.rev=0x82; assert(!step(22000,0) && !bus.writes);
    reset(5); bus.ok=0; assert(!step(22000,0) && !bus.writes);
    bus.ok=0x40; assert(!step(22000,0) && !bus.writes);
    reset(4); bus.ok=0x60; assert(!step(18000,0) && !bus.writes);
    reset(4); bus.input=0x40; assert(!step(18000,0) && !bus.writes);
    reset(4); row.battery_mc=42000; assert(!step(18000,0) && !bus.writes);
    reset(4); row.battery_mc=17999; assert(!step(18000,0) && !bus.writes);
    reset(4); bus.log_fail=1; assert(!step(18000,0) && bus.writes==1);
    assert(!step(18000,0) && bus.writes==1);
    for (int i=4;i<=5;i++) {
        reset(i); /* New SOC owner observes the actual mode in the dead band. */
        assert(step(77*256,0) && bus.writes==0 && bus.mode==i);
        next(); bus.mode^=1;
        assert(!step(77*256,0) && !bus.writes);
    }
    reset(4); assert(!step(77*256,1) && !bus.writes);
    reset(5); row.seq=31; assert(!step(77*256,1) && !bus.writes);
    reset(5); assert(step(77*256,1));
    next(); row.elapsed_ms+=5000; assert(!step(77*256,1) && !bus.writes);
    reset(5); bus.show=1;
    struct battery_reading r;
    assert(!battery_decode(&r,"E1 4 -5",1,now,now));
    assert(!battery_decode(&r,"P2 1 59999 59999 31417 19712 51200 64 49",1,now,now));
    for (int i=1;i<=61;i++) {
        char line[128];
        snprintf(line,sizeof line,"P2 %d %u %u 31417 19712 51200 %d %d",
                 i,row.boot_ms,row.boot_ms,bus.mode==5?64:65535,bus.mode==5?49:56);
        assert(battery_decode(&r,line,i,now,now));
        row.current_ua=r.current_ua;
        row.voltage_uv=r.voltage_uv;
        row.battery_mc=r.battery_mc;
        row.charger_detail=r.detail;
        row.gauge_ms=r.end_ms;
        assert(step(r.raw_soc,1));
        assert(bus.writes==(i>=2)+(i>=31) && bus.mode==(i>=2 && i<31 ? 4 : 5));
        next();
    }
    assert(!step(77*256,1) && bus.writes==2);
    puts("PASS 256 modes, 256 protections, 255 corrupt readbacks, 8 bus faults, policy and 61 trial rows");
    return 0;
}

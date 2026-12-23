/* Compile with -I pointing to the opt-in build for its P3 decoder. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <linux/i2c.h>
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

/* Model kernel ownership, exact wire messages and the meter store callback. */
typedef uint8_t u8;
typedef uint64_t u64;
static unsigned samples;
static bool stopped;
static struct {
    u8 mode, prot, ok, input, rev, live_detail;
    int calls, writes, readback_call, fail, mismatch, delay, log_fail, show;
    int busy, claimed, locked, contention, drift, sample_fail, detail_drift;
} bus;
static struct device_node { int n; } node;
static struct device { struct device_node *of_node; } dev={&node};
static struct i2c_adapter {
    int nr,retries;
    struct { struct device *parent; } dev;
} adapter={1,0,{&dev}};
static struct i2c_client { struct i2c_adapter *adapter; int addr; }
    top={&adapter,0x66}, charger={&adapter,0x69};
struct kernel_param;
struct kernel_param_ops {int (*set)(const char *,const struct kernel_param *);};
#define module_param_cb(...)
#define current_euid() 0
#define GLOBAL_ROOT_UID 0
#define uid_eq(x,y) ((x)==(y))
#define task_tgid_nr(x) 7
#define task_ppid_nr(x) 7
#define boot_ms() now
#define min(x,y) ((x)<(y)?(x):(y))
#define dev_name(x) "994000.i2c"
#define of_find_node_by_path(x) (&node)
#define of_node_put(x) ((void)(x))
#define i2c_get_adapter(n) ((n)==adapter.nr ? &adapter : NULL)
#define i2c_put_adapter(a) ((void)(a))
#define IS_ERR(x) (!(x))
#define PTR_ERR(x) (-EBUSY)
#define i2c_trylock_bus(a,f) (bus.locked=!bus.contention)
#define i2c_unlock_bus(a,f) (bus.locked=0)

static struct i2c_client *i2c_new_dummy_device(struct i2c_adapter *a,int addr)
{
    assert(a==&adapter && (addr==0x66 || addr==0x69));
    if (addr==bus.busy) return NULL;
    bus.claimed++;
    return addr==0x66 ? &top : &charger;
}
static void i2c_unregister_device(struct i2c_client *c)
{
    assert(!bus.locked && c && bus.claimed>0);
    bus.claimed--;
}
static int i2c_smbus_read_byte_data(struct i2c_client *c,u8 reg)
{
    assert(c==&charger);
    if (bus.sample_fail==reg) return -EIO;
    switch (reg) {
    case 0xb2: return bus.ok;
    case 0xb3: return bus.input;
    case 0xbd: return bus.prot;
    case 0xb7: return bus.mode;
    default: assert(0);
    }
}
static int __i2c_transfer(struct i2c_adapter *a,struct i2c_msg *m,int n)
{
    assert(a==&adapter && !a->retries && bus.locked && bus.claimed==2);
    int fail=++bus.calls==bus.fail;
    assert(!m[0].flags);
    if (n==1) {
        assert(m->addr==0x69 && m->len==2 && m->buf[0]==0xb7);
        assert((bus.mode==4 || bus.mode==5) && m->buf[1]==(bus.mode^1));
        bus.mode=m->buf[1];
        bus.writes++;
        bus.readback_call=bus.calls+1;
        return fail ? -EAGAIN : 1; /* Lost ACK with effect. */
    }
    assert(n==2 && m[0].len==1 && m[1].flags==I2C_M_RD &&
           m[1].addr==m[0].addr && m[1].len==1);
    if (fail) return 1; /* Short selector/read pair. */
    u8 reg=*m->buf;
    if (m->addr==0x66) {
        assert(reg<=1);
        *m[1].buf=reg ? bus.rev : 0x15;
    } else {
        assert(m->addr==0x69);
        *m[1].buf=reg==0xb4 ? bus.live_detail^bus.detail_drift :
                  i2c_smbus_read_byte_data(&charger,reg);
        if (reg==0xb7) {
            now+=bus.delay;
            *m[1].buf^=bus.calls==bus.readback_call ? bus.mismatch : bus.drift;
        }
    }
    return 2;
}
#include "charge_bus.inc"

static int put(const char *path,const char *request)
{
    assert(!strcmp(path,"/sys/module/pc_service_power/parameters/charge_once"));
    int result=charge_ops.set(request,NULL);
    assert(!bus.claimed && !bus.locked);
    int calls=bus.calls;
    assert(charge_ops.set(request,NULL)<0 && bus.calls==calls);
    return result;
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
    stopped=false;
    adapter.retries=0;
    row=(struct sample){.seq=1,.boot_ms=now,.gauge_ms=now,.battery_mc=30000,
        .cpu_mc=37000,.skin_mc=-1,.voltage_uv=4000000,.charger_detail=mode==4?0x38:0x31,.current_ua=mode==4?0:50000};
}

static int custom(unsigned raw, int trial, int stop, int resume)
{
    row.soc=raw/256;
    if (charge_snapshot(&charger,now+3000)) return 0;
    samples=row.seq;
    charge_stamp=row.gauge_ms;
    charge_soc=raw;
    charge_detail=bus.live_detail=row.charger_detail;
    struct battery_reading b={.raw_soc=raw,.mode=control.mode,.ok=control.ok,
        .input=control.input,.prot=control.prot,.end_ms=charge_stamp};
    return charge_step(&state,&meter,&row,&b,trial,stop,resume);
}

static int step(unsigned raw,int trial)
{
    return custom(raw,trial,80,75);
}

static void next(void)
{
    row.seq++;
    now+=30000;
    row.boot_ms=row.gauge_ms=now;
    row.elapsed_ms+=30000;
    row.charger_detail=bus.mode==4 ? 0x38 : 0x31;
    row.current_ua=bus.mode==4 ? 0 : 50000;
}

static void trial_until(unsigned seq)
{
    reset(5);
    while (row.seq<seq) {
        assert(step(75*256,1));
        next();
    }
}

static void current_limits(void)
{
    /* Equality is allowed. Changing direction or returning inside resets
     * the consecutive count. The third bad row wins over re-enable. */
    for (int sign=0;sign<2;sign++) {
        int edge=sign ? 30000 : -300000;
        int bad=sign ? 30001 : -300001;
        trial_until(23);
        int sequence[]={bad,bad,edge,bad,bad,-bad*11,bad,bad,bad};
        for (int i=0;i<9;i++) {
            row.current_ua=sequence[i];
            assert(step(75*256,1)==(i<8));
            next();
        }
        assert(bus.writes==1 && bus.mode==4 && state.failed);
        assert(!step(75*256,1) && bus.writes==1);
        reset(4);
        for (int i=0;i<3;i++) {
            row.current_ua=bad;
            assert(step(77*256,0)==(i<2));
            next();
        }
        assert(!bus.writes);
    }
}

static void resume_cases(void)
{
    /* At resume the first 0xb7 read is a fresh precondition. Only the
     * read immediately following the second write is its readback. */
    trial_until(31);
    bus.drift=0x10;
    assert(!step(75*256,1) && bus.writes==1 && bus.mode==4);
    trial_until(31);
    bus.mismatch=1;
    assert(!step(75*256,1) && bus.writes==2 && bus.mode==5);
    next();
    assert(!step(75*256,1) && bus.writes==2);

    for (unsigned i=0;i<16;i++) {
        trial_until(31);
        row.charger_detail=0x30+i;
        assert(step(75*256,1)==(i==8));
        assert(bus.writes==1+(i==8));
        /* Detail changed between the coordinator and locked transfer. */
        reset(4); bus.detail_drift=8^i;
        assert(step(75*256,0)==(i==8));
        assert(bus.writes==(i==8));
        reset(4);
        control=(struct charge_sample){0x5c,0x60,0x6c,4};
        charge_detail=bus.live_detail=0x30+i;
        assert((charge_change(&adapter,now+750)==0)==(i==8));
        assert(bus.writes==(i==8));
    }
    for (unsigned positive=1;positive<=4;positive++) {
        trial_until(32);
        assert(state.resume_left==3 && bus.writes==2);
        for (unsigned j=1;j<=3;j++) {
            row.current_ua=j==positive ? 781 : j==1 ? -10000 : 0;
            row.charger_detail=j==positive ? 0x31 : 0x38;
            assert(step(75*256,1)==(j<3 || positive<=3));
            next();
        }
        assert(!state.resume_left && state.inconclusive==(positive==4));
        assert(step(75*256,1)==(positive<=3) && bus.writes==2);
    }
}

int main(void)
{
    current_limits();
    resume_cases();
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
            assert(!step(80*256,0) && bus.calls==9);
        }
    }
    for (int i=1;i<=9;i++) {
        reset(5);
        bus.fail=i;
        assert(!step(80*256,0) && bus.calls==i && bus.writes==(i>=8));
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
    assert(custom(70*256,0,70,65) && bus.mode==4);
    reset(4);
    assert(!custom(0,0,75,75) && !bus.calls);
    reset(5); assert(!charge_step(&state,&meter,NULL,NULL,0,80,75) && !bus.calls);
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
    reset(4); assert(!step(50*256,1) && !bus.writes);
    reset(5); row.seq=31; assert(!step(50*256,1) && !bus.writes);
    reset(5); assert(step(50*256,1));
    next(); row.elapsed_ms+=5000; assert(!step(50*256,1) && !bus.writes);
    for (int i=0;i<2;i++) {
        reset(5); bus.busy=i?0x66:0x69;
        assert(!step(80*256,0) && !bus.calls && !bus.claimed);
    }
    reset(5); bus.contention=1; assert(!step(80*256,0) && !bus.calls);
    reset(5); adapter.retries=1; assert(!step(80*256,0) && !bus.calls);
    reset(5); bus.drift=0x10; assert(!step(80*256,0) && !bus.writes);
    reset(5); bus.sample_fail=0xb7; assert(!step(80*256,0) && !bus.writes);
    reset(4); row.current_ua=781; assert(step(80*256,0) && !bus.writes);
    reset(4); row.charger_detail=0x31; assert(!step(80*256,0) && !bus.writes);
    reset(5); row.charger_detail=0x34; assert(!step(50*256,1) && !bus.writes);
    reset(5); row.current_ua=0; assert(!step(50*256,1) && !bus.writes);
    reset(5); assert(!step(40*256-1,1) && !bus.writes);
    reset(5); assert(!step(75*256+1,1) && !bus.writes);
    reset(5); assert(step(40*256,1));
    for (int i=2;i<=30;i++) { next(); assert(step(75*256,1)); }
    next(); assert(!step(80*256,1) && bus.writes==1 && bus.mode==4);
    reset(5); bus.show=1;
    struct battery_reading r;
    assert(!battery_decode(&r,"E1 4 -5",1,now,now));
    assert(!battery_decode(&r,"P3 1 60000 60000 31417 12800 51200 0 59 92 96 108 4",1,now,now));
    assert(!battery_decode(&r,"P3 1 59999 59999 31417 12800 51200 64 49 92 96 108 5",1,now,now));
    for (int i=1;i<=61;i++) {
        char line[128];
        snprintf(line,sizeof line,"P3 %d %u %u 31417 12800 51200 %d %d 92 96 108 %u",
                 i,row.boot_ms,row.boot_ms,bus.mode==5?64:65535,bus.mode==5?49:56,bus.mode);
        assert(battery_decode(&r,line,i,now,now));
        row.current_ua=r.current_ua;
        row.voltage_uv=r.voltage_uv;
        row.battery_mc=r.battery_mc;
        row.charger_detail=r.detail;
        row.gauge_ms=r.end_ms;
        row.soc=r.soc;
        samples=i;
        charge_soc=r.raw_soc;
        charge_detail=bus.live_detail=r.detail;
        charge_stamp=r.end_ms;
        assert(!charge_snapshot(&charger,now+3000));
        assert(charge_step(&state,&meter,&row,&r,1,80,75));
        assert(bus.writes==(i>=2)+(i>=31) && bus.mode==(i>=2 && i<31 ? 4 : 5));
        next();
    }
    assert(!step(50*256,1) && bus.writes==2);
    puts("PASS 256 modes, 256 protections, 255 corrupt readbacks, 9 bus faults, 16 resume details, current limits, recovery and 61 trial rows");
    return 0;
}

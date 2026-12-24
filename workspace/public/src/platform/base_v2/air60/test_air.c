/* Exercise the actual decoder. Never open device nodes. Reconstruct the
 * ambiguous raw fields explicitly rather than claiming a raw phone capture. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "pc_power_calibration.h"
#include "decoder.inc"
#include "model.h"

static const char *failure;
static void s4_end(const char *name, int64_t value, int64_t limit, uint64_t at)
{
    failure=name;
    printf("refusal check=%s value=%lld limit=%lld ms=%llu\n",name,
        (long long)value,(long long)limit,(unsigned long long)at);
}

static void replay(void)
{
    int pct,age,temp,cpu,uv,detail,ua;
    unsigned count=0;
    while (scanf("%d%d%d%d%d%d%d",&pct,&age,&temp,&cpu,&uv,&detail,&ua)==7) {
        ++count;
        size_t j=0;
        while (j<sizeof pc_cal/sizeof *pc_cal && pc_cal[j].deci*100!=temp) j++;
        assert(j<sizeof pc_cal/sizeof *pc_cal);
        unsigned voltage=(uv*8+624)/625;
        int current=(abs(ua)*100+78124)/78125;
        if (ua<0) current=-current;
        for (unsigned i=0;i<2;i++) {
            char line[128];
            unsigned raw=pct*256+(i ? (pct==100 ? 65535-25600 : 255) : 0);
            /* The extra four bytes were not in BV21. No assumed write permission. */
            snprintf(line,sizeof line,"P3 %u 60000 60200 %d %u %u %u %d 0 0 0 0",
                     count,pc_cal[j].processed,raw,voltage,(uint16_t)current,detail);
            struct battery_reading b;
            assert(battery_decode(&b,line,count,60000,60200));
            assert(b.soc==pct && b.current_ua==ua && b.battery_mc==temp &&
                   b.voltage_uv==(unsigned)uv && b.detail==(unsigned)detail && b.raw_soc==raw);
            assert(age>=0 && age<5000 && cpu>0 && cpu<65000);
        }
    }
    assert(count && feof(stdin));
    printf("historical projected endpoints PASS count=%u\n",count);
}

int main(void)
{
    replay();
    struct battery_reading b;
    assert(!battery_decode(&b,"E1 4 -110",1,60000,60100));
    assert(!strcmp(failure,"gauge_charger_io"));
    assert(!battery_decode(&b,"P3 1 60000 63001 0 0 0 0 0 0 0 0 0",1,60000,63001));
    assert(!strcmp(failure,"meter_ms"));
    assert(!battery_decode(&b,"P3 1 60000",1,60000,60100));
    assert(!strcmp(failure,"meter_fields"));
    struct reading r={.age_ms=300,.battery_mc=30000,.cpu_mc=42000,.voltage_uv=4150000,
                      .wired=true,.protected_path_verified=true,.detail=0x31,.mode=5};
    unsigned inputs[]={60*256,80*256-1,80*256,80*256,60*256+1,60*256,60*256,25603};
    enum decision expected[]={KEEP,KEEP,WOULD_STOP,KEEP,KEEP,WOULD_RESUME,KEEP,WOULD_STOP};
    for (unsigned i=0;i<sizeof inputs/sizeof *inputs;i++) {
        r.soc256=inputs[i];
        struct result res=window(r);
        assert(res.action==expected[i]);
        /* Model perfect readback for the next tick only. */
        if (res.action==WOULD_STOP) { r.mode=4; r.detail=0x38; r.owned_stop=true; }
        if (res.action==WOULD_RESUME) { r.mode=5; r.detail=0x31; r.owned_stop=false; }
    }
    r.owned_stop=false;
    r.soc256=60*256;
    assert(window(r).action==OBSERVE);
    r.owned_stop=true;
    r.uncertain=true;
    assert(window(r).action==OBSERVE);
    puts("H0 hysteresis, inherited stop, I/O failure and ambiguity PASS");
}

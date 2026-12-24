/* Replay the available guest measurements through both admission profiles.
 * The observer's 30 s rows do not contain every sub-second timestamp. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdatomic.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "../../resident_ram/server_heat.h"
#include "storage_heat.h"
#include "pc_power_calibration.h"
#include "battery.inc"
static uint64_t stamp;
static uint64_t now_ms(void){return stamp;}
static struct {
    uint64_t health,last_cpu,last_ping,gauge_end,lan,usb,epoch,heat_at;
    int armed,permitted,done,stopped,failed,returning,battery,peak;
    _Atomic int slot_state,slot_stop,slot_heat;
} state,*life=&state;
static struct {uint64_t epoch;} proof;
static int fresh(uint64_t old,uint64_t now,uint64_t limit)
{return old && now>=old && now-old<limit;}
static char label[32];
static long long value,bound;
static int problem(const char *key,long long x,long long y)
{
    snprintf(label,sizeof label,"%s",key);
    value=x;
    bound=y;
    return 1;
}
#include "health.inc"
static void acm_note(const char *stage,int x){(void)stage;(void)x;}
#include "return.inc"
#if defined(SERVER6) || defined(SERVER7)
#include "heat_test.inc"
#endif
int main(void)
{
    int battery,cpu,soc;
    unsigned at,gauge,n=0;
    while (scanf("%u %u %d %d %d",&at,&gauge,&battery,&cpu,&soc)==5) {
        stamp=at;
        if (!n++) proof.epoch=life->epoch=stamp;
        life->battery=battery;
        life->peak=cpu;
        life->health=life->last_cpu=life->last_ping=life->lan=life->usb=stamp;
        life->gauge_end=gauge;
        life->armed=life->permitted=1;
        assert(service_live() && soc>35 && soc<=100);
#if defined(SERVER6) || defined(SERVER7)
        printf("replay cpu=%d level=%u\n",cpu,s4_target(0,cpu,1,0));
#endif
    }
    assert(n && feof(stdin));
#if defined(SERVER6) || defined(SERVER7)
    heat_test();
#endif
    life->battery=-1;
    assert(!service_live() && !strcmp(label,"battery_min_mc") && value==-1 && !bound);
    life->battery=0;
    assert(service_live());
    life->battery=44999;
    assert(service_live());
    life->battery=45000;
    assert(!service_live() && !strcmp(label,"battery_max_mc") && value==45000 && bound==45000);
    life->battery=battery;
    life->peak=S4_STORAGE_STOP-1;
    assert(service_live());
    life->peak=S4_STORAGE_STOP;
    assert(!service_live() && !strcmp(label,"cpu_max_mc") && value==S4_STORAGE_STOP && bound==S4_STORAGE_STOP);
    life->peak=cpu;
    life->last_cpu=stamp-750;
    assert(!service_live() && !strcmp(label,"cpu_ms") && value==750 && bound==750);
    life->last_cpu++;
    assert(service_live());
    struct battery_reading b;
    char line[128];
    for (unsigned i=0;i<=65536;i++) {
        size_t j=0;
        while (pc_cal[j].deci!=340) j++;
        snprintf(line,sizeof line,"P2 1 1 2 %d %u 55510 0 2",pc_cal[j].processed,i);
        int ok=battery_decode(&b,line,1,1,3);
        assert(i==65536 ? !ok : ok && b.soc==(i>25600?100:i/256));
    }
    assert(request_disk_stop(stamp+1) && life->slot_stop && life->slot_state==3);
    life->slot_state=1;
    assert(!request_disk_stop(stamp));
    life->slot_state=2;
    assert(request_disk_stop(stamp));
    life->slot_state=4;
    assert(!request_disk_stop(stamp));
    printf("%u rows, gauge range, freshness and release states PASS\n",n);
}

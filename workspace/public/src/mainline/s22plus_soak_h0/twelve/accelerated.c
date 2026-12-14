/* H0 only. Reuse the generated VM actor. No driver, credentials, timer
 * handoff or real load. Advance a private integer at each absolute sleep. */
#define _GNU_SOURCE
#define BACKUP_VM 1
#define CPU_CASE 8U
#define SUSTAIN_SECONDS 43210U
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "packet.inc"
static struct { char tag; struct cpu_trace trace; } perf;
static uint64_t tick;
static int mode;
static uint64_t uptime_ms(void) { return tick; }
static int advance(int id, int flags, const struct timespec *at, struct timespec *rem)
{
    if (id!=CLOCK_BOOTTIME || flags!=TIMER_ABSTIME || rem) return EINVAL;
    uint64_t due=(uint64_t)at->tv_sec*1000+at->tv_nsec/1000000;
    if (due<=tick || due-tick>200) return EINVAL;
    tick=due;
    if (mode==1 && tick==43300000) tick+=800;
    return 0;
}
static int notify_owner(const char *path, char tag)
{
    (void)path;
    if (tag=='H') {
        if (mode==2 && tick>=43300000) return 0;
        ++perf.trace.health_checks;
    }
    return 1;
}
static int supervising(const char *path) { (void)path; return !(mode==3 && tick>=43300000); }
static pid_t active_lighttpd(void) { return 43; }
#define clock_nanosleep advance
#include "actor.inc"
#undef clock_nanosleep

static int simulate(int fault)
{
    memset(&perf,0,sizeof perf);
    last_scan=load_start=load_end=worker_mask=period_peak=0;
    halted=0;allowed_until=0;
    mode=fault;
    tick=100000;
    int result=cpu_window(43,tick);
    if (fault) return TRACE.error==(fault==1 ? 62 : fault==2 ? 108 : 93) &&
        !allowed_until && !worker_mask && TRACE.health_checks<SUSTAIN_SECONDS;
    TRACE.first=13;
    for (unsigned j=0;j<721;j++) {
        uint32_t at=108000+60000*j;
        TRACE.battery[j]=(struct long_meter){at,at+5,25762,245};
    }
    TRACE.meters=721;
    return result && !TRACE.error && !TRACE.stop_ms && TRACE.scans==216081 &&
        TRACE.health_checks==43210 && TRACE.count==4322 &&
        TRACE.end-TRACE.begin==43210000 && tick==43342000;
}
int main(void)
{
    int in_vm=getpid()==1;
    int fd=in_vm?open("/fixture-console",O_WRONLY|O_NOFOLLOW):STDOUT_FILENO;
    if(fd<0)return 1;
    int ok=simulate(1) && simulate(2) && simulate(3) && simulate(0);
    if(!in_vm) {
        if(!ok) return 2;
        return fwrite(&TRACE,1,sizeof TRACE,stdout)!=sizeof TRACE;
    }
    uint64_t hash=14695981039346656037ULL;
    for(size_t i=0;i<sizeof TRACE;i++)
        hash=(hash^((const unsigned char *)&TRACE)[i])*1099511628211ULL;
    dprintf(fd,"N9 accelerated %d %u %u %u %016llx\nN9 end\n",ok,TRACE.scans,
            TRACE.health_checks,TRACE.count,(unsigned long long)hash);
    for(;;)pause();
}

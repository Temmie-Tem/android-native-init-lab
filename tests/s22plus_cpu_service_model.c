/* AArch64, host only. No target sysfs or governor accesses. */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/mman.h>
#include "cpu_packet.inc"
static struct { unsigned char tag; struct cpu_trace trace; } perf;
static uint64_t now_ms(void)
{
    struct timespec t;
    assert(!clock_gettime(CLOCK_BOOTTIME,&t));
    return t.tv_sec*1000ULL+t.tv_nsec/1000000;
}
static uint64_t uptime_ms(void){return now_ms();}
static struct {
    unsigned count,first,error;
    struct { int deci,power_error;uint64_t end; } samples[2];
} experiment;
static unsigned fast_mask,fail_at;
static const char *const paths[]={
    "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor",
    "/sys/devices/system/cpu/cpu4/cpufreq/scaling_governor",
    "/sys/devices/system/cpu/cpu7/cpufreq/scaling_governor"
};
static int check_path(const char *p)
{
    for(unsigned i=0;i<3;i++)if(!strcmp(paths[i],p))return i;
    abort();
}
static int gov_open(const char *p,int flags)
{
    assert(flags==(O_WRONLY|O_CLOEXEC|O_NOFOLLOW));
    return check_path(p);
}
static ssize_t gov_write(int j,const char *s,size_t n)
{
    assert(j>=0 && j<3);
    if(!strcmp(s,"performance")){
        if(fail_at==j+1)return -1;
        fast_mask|=1U<<j;
    }else{
        assert(!strcmp(s,"schedutil"));
        fast_mask&=~(1U<<j);
    }
    return n;
}
static int parameter(const char *p,char *s,size_t n)
{
    snprintf(s,n,"%s",fast_mask&(1U<<check_path(p))?"performance":"schedutil");
    return 0;
}
#define open gov_open
#define write gov_write
#define close(fd) (0)
#include "cpu_owner.inc"
#undef close
#undef open
#undef write

static int temp;
static int sensor_open(const char *path,int flags)
{
    (void)path;(void)flags;
    if(!temp)return -1;
    int f=memfd_create("value",MFD_CLOEXEC);
    assert(f>=0 && dprintf(f,"%d\n",temp)>0 && !lseek(f,0,SEEK_SET));
    return f;
}
static int late,benchmarks;
static int notify_owner(const char *s,char tag)
{
    (void)s;
    int rc=cpu_command(tag);
    if(late && tag=='G')usleep(260000);
    return rc;
}
static int supervising(const char *s){(void)s;return 1;}
static int active_lighttpd(void){return 0;}
static void perf_sample(unsigned n){(void)n;benchmarks++;}
static void fail(const char *s){(void)s;abort();}
#define open sensor_open
#include "cpu_actor.inc"
#undef open
int main(void)
{
    experiment.first=experiment.count=1;
    experiment.samples[0].deci=321;
    experiment.samples[0].end=now_ms();
    if(CPU_CASE==1){
        last_scan=now_ms()-260;
        cpu_second(22);
        assert(TRACE.error==94 && !fast_mask && !cpu_calls && !benchmarks);
        TRACE.error=0;last_scan=now_ms();late=1;
        cpu_second(22);
        assert(TRACE.error==95 && !fast_mask && cpu_calls==1 && cpu_restored==1 && !benchmarks);
        TRACE.error=0;late=0;
        assert(cpu_command('G') && fast_mask==7);
        assert(cpu_command('U') && !fast_mask && cpu_restored==2);
        assert(cpu_command('G'));
        assert(!cpu_expiry(cpu_deadline) && !fast_mask && cpu_refused);
        cpu_refused=0;fail_at=2;
        assert(!cpu_command('G') && !fast_mask && !cpu_pending);
        cpu_refused=0;experiment.samples[0].deci=350;
        assert(!cpu_command('G') && !fast_mask);
    }else{
        assert(cpu_command('H'));
        temp=45000;cpu_scan();assert(TRACE.error==61);
        TRACE.error=0;temp=0;cpu_scan();assert(TRACE.error==40);
        TRACE.error=0;temp=33000;cpu_scan();assert(!TRACE.error);
        load_start=now_ms();load_end=load_start+2500;
        temp=70000;cpu_scan();assert(TRACE.error==60 && !atomic_load(&allowed_until));
        TRACE.error=0;temp=33000;last_scan=now_ms()-760;
        cpu_scan();assert(TRACE.error==62);
        atomic_store(&allowed_until,now_ms()+180);
        assert(!pthread_create(&workers[0],NULL,cpu_work,NULL));
        assert(!pthread_join(workers[0],NULL));
        assert(atomic_load(&halted) && atomic_load(&work[0])>0);
        assert(TRACE.busy_ms[0]>0 && now_ms()<load_end);
        atomic_store(&halted,0);
        atomic_store(&allowed_until,now_ms()+500);
        assert(!pthread_create(&workers[1],NULL,cpu_work,(void *)1));
        usleep(60000);
        TRACE.error=0;temp=70000;cpu_scan();
        assert(!pthread_join(workers[1],NULL));
        assert(TRACE.error==60 && !atomic_load(&allowed_until));
    }
    return 0;
}

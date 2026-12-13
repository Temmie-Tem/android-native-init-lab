/* Fixed SESSION comparison. Only the watchdog process can touch the early
 * private sysfs. No PMIC, thermal, charger, voltage or frequency writes. */
#include <inttypes.h>
#include <sched.h>
#include "pc_power_calibration.h"

#define IDLE_CPU_COUNT 8
#define IDLE_SAMPLE_GAP 12
struct idle_cpu { uint64_t wfi_count, wfi_us, deep_count, deep_us, rejected; };
struct idle_sample {
    uint64_t ms;
    struct idle_cpu cpu[IDLE_CPU_COUNT];
    int power_error, processed, deci;
    unsigned soc, voltage, current;
    unsigned long long begin, end;
};
static struct {
    unsigned first, count, changed;
    int error, power_setup, unsafe;
    unsigned witnessed;
    struct idle_sample samples[2];
} experiment;

#ifndef BACKUP_VM
static int idle_path(char *dst,size_t cap,unsigned cpu,int state,const char *field)
{
    int n=snprintf(dst,cap,"/sys/devices/system/cpu/cpu%u/cpuidle/state%d/%s",cpu,state,field);
    return n<=0 || (size_t)n>=cap;
}
static int idle_counter(unsigned cpu,int state,const char *field,uint64_t *out)
{
    char path[120],buf[32],extra;
    if(idle_path(path,sizeof(path),cpu,state,field) || parameter(path,buf,sizeof(buf)) ||
       buf[0]<'0' || buf[0]>'9' || sscanf(buf,"%"SCNu64"%c",out,&extra)!=1)return -1;
    return 0;
}
static int idle_topology(int disabled)
{
    char path[120],text[80];
    if(get_nprocs()!=8 || parameter("/sys/devices/system/cpu/online",text,sizeof text) ||
       strcmp(text,"0-7") || parameter("/sys/devices/system/cpu/cpuidle/current_driver",text,sizeof text) ||
       strcmp(text,"psci_idle"))return 1;
    for(unsigned cpu=0;cpu<IDLE_CPU_COUNT;cpu++){
        uint64_t value;
        if(idle_path(path,sizeof path,cpu,0,"name") || parameter(path,text,sizeof text) || strcmp(text,"WFI") ||
           idle_counter(cpu,0,"disable",&value) || value)return 2;
        if(idle_path(path,sizeof path,cpu,1,"name") || parameter(path,text,sizeof text) ||
           strcmp(text,cpu<4?"cpu-sleep-0-0":"cpu-sleep-1-0"))return 3;
        if(idle_counter(cpu,1,"disable",&value) || value!=(uint64_t)disabled)return 4;
        if(idle_path(path,sizeof path,cpu,2,"name") || access(path,F_OK)==0 || errno!=ENOENT)return 5;
    }
    return 0;
}
static int idle_write(unsigned cpu,int disabled)
{
    char path[120];uint64_t value;
    if(cpu>=IDLE_CPU_COUNT || idle_path(path,sizeof path,cpu,1,"disable"))return -1;
    int fd=open(path,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);
    if(fd<0)return -1;
    ssize_t n=write(fd,disabled?"1\n":"0\n",2);
    if(close(fd) || n!=2 || idle_counter(cpu,1,"disable",&value) || value!=(uint64_t)disabled)return -1;
    return 0;
}
static int idle_stats(struct idle_sample *s)
{
    for(unsigned i=0;i<IDLE_CPU_COUNT;i++){
        struct idle_cpu *c=&s->cpu[i];
        if(idle_counter(i,0,"usage",&c->wfi_count) || idle_counter(i,0,"time",&c->wfi_us) ||
           idle_counter(i,1,"usage",&c->deep_count) || idle_counter(i,1,"time",&c->deep_us) ||
           idle_counter(i,1,"rejected",&c->rejected))return -1;
    }
    return 0;
}
static int meter_load(void)
{
    if(load_once("/pc-power/pc_service_power.ko") || load_once("/pc-power/qcom-vadc-common.ko") ||
       load_once("/pc-power/qcom-spmi-adc5.ko"))return -errno;
    return 0;
}
static int meter_line(char *buf,size_t cap)
{
    return parameter("/sys/module/pc_service_power/parameters/snapshot",buf,cap);
}
#else
/* VM exercises timing and framing, never real PSCI or battery evidence. */
static unsigned model_enabled;
static int idle_topology(int disabled){return model_enabled!=(disabled?0:255);}
static int idle_write(unsigned cpu,int disabled)
{
    if(disabled)model_enabled&=~(1U<<cpu);
    else model_enabled|=1U<<cpu;
    return 0;
}
static int idle_stats(struct idle_sample *s)
{
    for(unsigned i=0;i<IDLE_CPU_COUNT;i++){
        s->cpu[i]=(struct idle_cpu){s->ms,100*s->ms,IDLE_DEEP?s->ms:0,IDLE_DEEP?700*s->ms:0,0};
    }
    return 0;
}
static int meter_load(void){return 0;}
static int meter_line(char *buf,size_t cap)
{
    uint64_t now=now_ms();
    snprintf(buf,cap,"P1 %u %"PRIu64" %"PRIu64" 25762 20480 52000 128",experiment.count+1,now,now);
    return 0;
}
#endif

static int meter_read(struct idle_sample *s)
{
    char buf[128],extra;unsigned ordinal;
    if(experiment.power_setup)return experiment.power_setup;
    if(meter_line(buf,sizeof buf))return -EIO;
    int stage=0,rc=0;
    if(sscanf(buf,"E1 %d %d%c",&stage,&rc,&extra)==2 && stage>=1 && stage<=5 && rc<0 && rc>=-4095)
        return rc;
    if(sscanf(buf,"P1 %u %llu %llu %d %u %u %u%c",&ordinal,&s->begin,&s->end,&s->processed,
       &s->soc,&s->voltage,&s->current,&extra)!=7 || ordinal!=experiment.count+1 ||
       s->begin<s->ms || s->end<s->begin || s->end-s->ms>3000 || s->end>now_ms() ||
       s->soc>65535 || s->voltage>65535 || s->current>65535)return -EPROTO;
    for(size_t i=0;i<sizeof(pc_cal)/sizeof(pc_cal[0]);i++){
        if(pc_cal[i].processed!=s->processed)continue;
        s->deci=pc_cal[i].deci;
        return s->deci>0 && s->deci<420?0:-ERANGE;
    }
    return -ENODATA;
}

/* A disable write does not wake an already suspended CPU. Run on every
 * core, both to flush outstanding residency intervals and to witness wake.
 * Never delegate to a child which would inherit the watchdog descriptor. */
static int idle_visit(void)
{
    cpu_set_t original,one;
    uint64_t start=now_ms();
    if(sched_getaffinity(0,sizeof original,&original))return -1;
    unsigned seen=0;
    for(int i=0;i<IDLE_CPU_COUNT;i++){
        if(!CPU_ISSET(i,&original) || now_ms()-start>=1000)break;
        CPU_ZERO(&one);CPU_SET(i,&one);
        if(sched_setaffinity(0,sizeof one,&one) || sched_getcpu()!=i)break;
        seen|=1U<<i;
    }
    if(sched_setaffinity(0,sizeof original,&original) || now_ms()-start>=1000 || seen!=255)
        return -1;
    return 0;
}
static int idle_restore(void)
{
    if(experiment.unsafe)return -1;
    if(!experiment.changed)return 0;
    int rc=0;
    for(unsigned i=0;i<IDLE_CPU_COUNT;i++){
        if(!(experiment.changed & (1U<<i)))continue;
        if(idle_write(i,1))rc=-1;
        else experiment.changed&=~(1U<<i);
    }
    if(rc || experiment.changed || idle_topology(1) || idle_visit() || idle_topology(1)){
        experiment.unsafe=1;
        return -1;
    }
    experiment.witnessed|=4;
    return 0;
}

/* Called only immediately after an acknowledged keepalive and ACTIVE. */
static int idle_tick(unsigned step,uint64_t ping)
{
    if(!idle_service || experiment.error || experiment.count==2)return 0;
    if(!experiment.first){
        if(!step || ping<60000 || ping>=150000){experiment.error=6;return 0;}
        experiment.first=step;
        if(experiment.power_setup){experiment.error=12;return 0;}
        experiment.error=idle_topology(1);
        if(experiment.error)return 0;
        if(IDLE_DEEP){
            for(unsigned i=0;i<IDLE_CPU_COUNT;i++){
                if(now_ms()-ping>=3000){experiment.error=7;break;}
                experiment.changed|=1U<<i;
                if(idle_write(i,0)){experiment.error=8;break;}
            }
            if(experiment.error)return idle_restore();
        }
        return 0;
    }
    if(step!=experiment.first+1+experiment.count*IDLE_SAMPLE_GAP)return 0;
    struct idle_sample *s=&experiment.samples[experiment.count];
    s->ms=now_ms();
    if(idle_topology(!IDLE_DEEP) || idle_visit() || idle_stats(s) || now_ms()-s->ms>=1000){
        experiment.error=9;
        return idle_restore();
    }
    experiment.witnessed|=1U<<experiment.count;
    s->power_error=meter_read(s);
    experiment.count++;
    dprintf(2,"IDLE_SAMPLE n=%u mode=%d meter=%d\n",experiment.count,IDLE_DEEP,s->power_error);
    if(s->power_error || experiment.count==2){
        if(s->power_error)experiment.error=10;
        if(idle_restore())return -1;
        if(idle_topology(1))experiment.error=11;
    }
    return 0;
}

/* A single measurement record, only after release and DISABLED. */
static int idle_publish(int ctl)
{
    unsigned char data[3074]={0};
    char *p=(char *)data+2;
    size_t len=0;
#define APPEND(...) do { int k=snprintf(p+len,3072-len,__VA_ARGS__); \
    if(k<=0 || (size_t)k>=3072-len)return -1; len+=(size_t)k; } while(0)
    APPEND("I1 %d %d %u %u %u",IDLE_DEEP,experiment.error,experiment.first,experiment.count,experiment.witnessed);
    for(unsigned n=0;n<experiment.count;n++){
        const struct idle_sample *s=&experiment.samples[n];
        APPEND(" %"PRIu64" %d %llu %llu %d %d %u %u %u",s->ms,s->power_error,s->begin,s->end,
               s->processed,s->deci,s->soc,s->voltage,s->current);
        for(unsigned i=0;i<IDLE_CPU_COUNT;i++){
            const struct idle_cpu *c=&s->cpu[i];
            APPEND(" %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64,
                c->wfi_count,c->wfi_us,c->deep_count,c->deep_us,c->rejected);
        }
    }
    APPEND("\n");
#undef APPEND
    data[0]=len>>8;data[1]=len&255;
    return send(ctl,data,len+2,MSG_NOSIGNAL|MSG_DONTWAIT)==(ssize_t)(len+2)?0:-1;
}

/* CPU experiment in the existing read-only service observer. The watchdog
 * fd lives in a separate process. No executable, path or work from the LAN. */
#include <dirent.h>
#include <pthread.h>
#include <stdatomic.h>
#define TRACE perf.trace
#define CPU_EXTENDED (CPU_CASE==6 || CPU_CASE==7)
#define CPU_SECONDS (CPU_EXTENDED?52U:48U)
#define CPU_END (12U+CPU_SECONDS)
#define CPU_FINAL (CPU_END+4U)
#define CPUSOCK "/run/control/session-release"
#define WARM_LIMIT 45000U
#define RUN_CUTOFF 70000U
static const char *const cpu_zones[]={
    "cpu0-thermal","cpu1-thermal","cpu2-thermal","cpu3-thermal",
    "cpu4-top-thermal","cpu4-bottom-thermal","cpu5-top-thermal","cpu5-bottom-thermal",
    "cpu6-top-thermal","cpu6-bottom-thermal","cpu7-top-thermal","cpu7-middle-thermal","cpu7-bottom-thermal",
    "cpuss0-thermal","cpuss1-thermal","cpuss3-thermal","cpuss4-thermal"
};
static char sensors[17][96];
static uint64_t last_scan,load_start,load_end;
static unsigned period_peak,worker_mask;
static _Atomic uint64_t allowed_until;
static _Atomic unsigned halted,work[8];
static pthread_t workers[8];
static unsigned last_work[3];

static void cpu_stop(unsigned error)
{
    if(!TRACE.error)TRACE.error=error;
    atomic_store(&allowed_until,0);
    if(load_start && !TRACE.stop_ms)TRACE.stop_ms=uptime_ms()-load_start;
}

static int cpu_text(const char *path,char *s,size_t n)
{
    int f=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(f<0)return -1;
    ssize_t k=read(f,s,n-1);
    if(close(f) || k<=0 || (size_t)k>=n-1 || s[k-1]!='\n')return -1;
    while(k && (s[k-1]=='\n' || s[k-1]==' '))k--;
    s[k]=0;
    return k?0:-1;
}

static int cpu_uint(const char *path,unsigned *v)
{
    char s[32],tail;
    return cpu_text(path,s,sizeof s) || s[0]<'0' || s[0]>'9' ||
           sscanf(s,"%u%c",v,&tail)!=1;
}

static void cpu_setup(void)
{
    TRACE.mode=CPU_CASE;
#ifdef BACKUP_VM
    TRACE.zones=17;
    for(unsigned j=0;j<3;j++){
        TRACE.range[j][0]=TRACE.range[j][2]=4000;
        TRACE.range[j][1]=TRACE.range[j][3]=18000+4000*j;
    }
#else
    DIR *d=opendir("/sys/class/thermal");
    if(!d){cpu_stop(1);return;}
    struct dirent *de;
    for(unsigned n=0;n<256 && (de=readdir(d));n++){
        char path[96],text[96],tail;
        unsigned id;
        if(sscanf(de->d_name,"thermal_zone%u%c",&id,&tail)!=1 || id>255)continue;
        snprintf(path,sizeof path,"/sys/class/thermal/thermal_zone%u/type",id);
        if(cpu_text(path,text,sizeof text))continue;
        for(unsigned k=0;k<17;k++)if(!strcmp(text,cpu_zones[k])){
            if(sensors[k][0])cpu_stop(2);
            snprintf(sensors[k],sizeof sensors[k],"/sys/class/thermal/thermal_zone%u/temp",id);
            TRACE.zones++;
        }
    }
    closedir(d);
    if(TRACE.zones!=17){cpu_stop(3);return;}
    const char *groups[]={"0 1 2 3","4 5 6","7"};
    const char *limits[]={"cpuinfo_min_freq","cpuinfo_max_freq","scaling_min_freq","scaling_max_freq"};
    for(unsigned j=0;j<3;j++){
        char name[128],s[80];
        if(cpu_path(name,sizeof name,j,"related_cpus") || cpu_text(name,s,sizeof s) ||
           strcmp(s,groups[j])){cpu_stop(10+j);return;}
        if(cpu_path(name,sizeof name,j,"scaling_driver") || cpu_text(name,s,sizeof s) ||
           strcmp(s,"qcom-cpufreq-hw")){cpu_stop(13+j);return;}
        if(cpu_path(name,sizeof name,j,"scaling_governor") || cpu_text(name,s,sizeof s) ||
           strcmp(s,"schedutil")){cpu_stop(16+j);return;}
        for(unsigned k=0;k<4;k++){
            unsigned v;
            if(cpu_path(name,sizeof name,j,limits[k]) || cpu_uint(name,&v) ||
               v<100000 || v>4000000){cpu_stop(20+4*j+k);return;}
            TRACE.range[j][k]=(v+50)/100;
        }
        uint16_t *a=TRACE.range[j];
        if(a[0]>a[2] || a[2]>a[3] || a[3]>a[1]){cpu_stop(32+j);return;}
    }
#endif
}

/* Record only three IRQ totals. IRQ activity is not a thermal diagnosis. */
static void cpu_irqs(unsigned slot)
{
    for(unsigned j=0;j<3;j++)TRACE.irq[slot][j]=65535;
#ifndef BACKUP_VM
    FILE *f=fopen("/proc/interrupts","re");
    if(!f)return;
    char s[512];
    for(unsigned n=0;n<1024 && fgets(s,sizeof s,f);n++){
        char *a=strchr(s,':'),*r=strstr(s,"dcvsh-irq-");
        unsigned cpu;
        if(!a || !r || sscanf(r,"dcvsh-irq-%u",&cpu)!=1 || cpu>7)continue;
        unsigned total=0,x;int used;
        a++;
        for(unsigned k=0;k<8;k++){
            if(sscanf(a,"%u%n",&x,&used)!=1 || x>=65535-total){total=65535;break;}
            a+=used;total+=x;
        }
        TRACE.irq[slot][cpu<4?0:cpu<7?1:2]=total;
    }
    fclose(f);
#endif
}

static void cpu_scan(void)
{
    if(TRACE.error)return;
    unsigned peak=0;
    uint64_t before=uptime_ms();
    for(unsigned k=0;k<17;k++){
        unsigned v;
#ifdef BACKUP_VM
        (void)sensors;(void)cpu_zones;
        v=36000+100*k;
#else
        if(cpu_uint(sensors[k],&v) || v<1000 || v>125000){cpu_stop(40+k);return;}
#endif
        if(v>peak)peak=v;
        if(v/100>TRACE.peak[k])TRACE.peak[k]=v/100;
    }
    uint64_t now=uptime_ms();
    unsigned gap=last_scan?(unsigned)(now-last_scan):0;
    if(gap>TRACE.longest_gap)TRACE.longest_gap=gap;
    if(peak/100>period_peak)period_peak=peak/100;
    last_scan=now;TRACE.scans++;
    if(peak>=RUN_CUTOFF){cpu_stop(60);return;}
    if(!load_start && peak>=WARM_LIMIT){cpu_stop(61);return;}
    if(now-before>=200 || gap>=750 || atomic_load(&halted)){cpu_stop(62);return;}
    if(load_start && now<load_end && worker_mask)
        atomic_store(&allowed_until,now+700<load_end?now+700:load_end);
}

static uint64_t thread_ms(void)
{
    struct timespec t;
    if(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t))return 0;
    return t.tv_sec*1000+t.tv_nsec/1000000;
}

static void *cpu_work(void *arg)
{
    unsigned cpu=(uintptr_t)arg;
    cpu_set_t one;CPU_ZERO(&one);CPU_SET(cpu,&one);
    if(sched_setaffinity(0,sizeof one,&one) || sched_getcpu()!=(int)cpu ||
       nice(10)<0){atomic_store(&halted,1);return NULL;}
    uint64_t start=thread_ms();
    for(;;){
        uint64_t now=uptime_ms(),until=atomic_load(&allowed_until);
        if(!until || now>=load_end || atomic_load(&halted))break;
        if(now>=until){atomic_store(&halted,1);break;}
        uint64_t v=0x3141592653589793ULL;
        asm volatile("" : "+r"(v));
        for(unsigned k=0;k<131072;k++){v^=v<<13;v^=v>>7;v^=v<<17;}
        if(v!=0xabf6f890466cf44dULL || sched_getcpu()!=(int)cpu){atomic_store(&halted,1);break;}
        atomic_fetch_add_explicit(&work[cpu],1,memory_order_relaxed);
    }
    TRACE.busy_ms[cpu]=thread_ms()-start;
    return NULL;
}

static void cpu_start(void)
{
    if(TRACE.error)return;
    if(CPU_CASE>=2 && !notify_owner(CPUSOCK,'H')){cpu_stop(63);return;}
    if(uptime_ms()-last_scan>=250){cpu_stop(64);return;}
    load_start=uptime_ms();load_end=load_start+1000*CPU_SECONDS;
    if(CPU_CASE<2)return;
    worker_mask=CPU_CASE==2?255:15;
    atomic_store(&allowed_until,last_scan+700);
    for(unsigned j=0;j<8;j++)if(worker_mask&(1U<<j)){
#ifndef BACKUP_VM
        if(pthread_create(&workers[j],NULL,cpu_work,(void *)(uintptr_t)j)){
            cpu_stop(65);break;
        }
#endif
        TRACE.workers|=1U<<j;
    }
}

static void cpu_join(void)
{
    atomic_store(&allowed_until,0);
    for(unsigned j=0;j<8;j++)if(TRACE.workers&(1U<<j)){
#ifdef BACKUP_VM
        (void)workers;
        TRACE.busy_ms[j]=47800;
#else
        if(pthread_join(workers[j],NULL))fail("CPU join");
        if(!TRACE.busy_ms[j])cpu_stop(66);
#endif
    }
    worker_mask=0;
    if(atomic_load(&halted))cpu_stop(67);
}

static void cpu_sample(int fast)
{
    if(TRACE.error || TRACE.count>=CPU_SECONDS/2+3)return;
    struct cpu_row *r=&TRACE.rows[TRACE.count];
    uint64_t now=uptime_ms();
    if(!TRACE.begin)TRACE.begin=now;
    if(now-TRACE.begin>=65000){cpu_stop(68);return;}
    r->elapsed=now-TRACE.begin;r->peak=period_peak;period_peak=0;
    for(unsigned j=0;j<3;j++){
#ifdef BACKUP_VM
        unsigned val=(fast || worker_mask)?TRACE.range[j][3]:4000;
        r->policy[j][0]=r->policy[j][1]=val;
        r->policy[j][2]=TRACE.range[j][3];
#else
        char path[128],text[48];
        if(cpu_path(path,sizeof path,j,"scaling_governor") || cpu_text(path,text,sizeof text) ||
           strcmp(text,fast?"performance":"schedutil")){cpu_stop(70+j);return;}
        const char *keys[]={"scaling_cur_freq","cpuinfo_cur_freq","scaling_max_freq"};
        for(unsigned k=0;k<3;k++){
            unsigned v;
            if(cpu_path(path,sizeof path,j,keys[k]) || cpu_uint(path,&v) ||
               v<100000 || v>4000000){cpu_stop(80+3*j+k);return;}
            r->policy[j][k]=(v+50)/100;
        }
#endif
        unsigned total=0;
        for(unsigned c=domains[j];c<(j==2?8:domains[j+1]);c++)
            total+=atomic_load_explicit(&work[c],memory_order_relaxed);
#ifdef BACKUP_VM
        if(TRACE.workers&(1U<<domains[j]))total=(TRACE.count<CPU_SECONDS/2+1?TRACE.count:CPU_SECONDS/2+1)*100;
#endif
        if(total-last_work[j]>65535){cpu_stop(90);return;}
        r->chunks[j]=total-last_work[j];last_work[j]=total;
    }
    TRACE.count++;
}

static int cpu_second(unsigned seconds)
{
    if(seconds==10){cpu_setup();cpu_irqs(0);cpu_scan();cpu_sample(0);}
    if(seconds==12)cpu_start();
    if(seconds==CPU_END)cpu_join();
    int probe=seconds>=12 && seconds<=52 && (seconds-12)%10==0;
    int fast=probe && CPU_CASE==1 && !TRACE.error;
    if(fast && uptime_ms()-last_scan>=250){cpu_stop(94);fast=0;}
    if(fast && !notify_owner(CPUSOCK,'G')){cpu_stop(91);fast=0;}
    /* A delayed reply must not authorize work from stale TSENS readings.
     * Keep fast set on a late success so the release below still runs. */
    if(fast && uptime_ms()-last_scan>=250)cpu_stop(95);
    if((seconds>=12 && seconds<=CPU_END && !(seconds%2)) || seconds==CPU_FINAL)cpu_sample(fast);
    if(probe && !TRACE.error)perf_sample((seconds-12)/10);
    if(fast && !notify_owner(CPUSOCK,'U'))cpu_stop(92);
    if(seconds==CPU_FINAL)cpu_irqs(1);
    if(seconds==(CPU_CASE>=5?80U:CPU_FINAL)){
        perf.tag='P';
        if(!notify_owner(CPUSOCK,'P'))return -1;
    }
    return 0;
}

static void cpu_post(unsigned n,unsigned j)
{
#ifdef BACKUP_VM
    TRACE.after[n].freq[j][0]=TRACE.after[n].freq[j][1]=TRACE.range[j][3];
#else
    const char *keys[]={"scaling_cur_freq","cpuinfo_cur_freq"};
    for(unsigned k=0;k<2;k++){
        char path[128];unsigned v;
        if(cpu_path(path,sizeof path,j,keys[k]) || cpu_uint(path,&v) || v<100000 || v>4000000){
            cpu_stop(100+2*j+k);return;
        }
        TRACE.after[n].freq[j][k]=(v+50)/100;
    }
#endif
}

/* CPU_HTTP_CLIENT */
static int cpu_window(pid_t pid,uint64_t start)
{
    for(unsigned i=1;i<=82;i++){
        for(unsigned k=0;k<5;k++){
            uint64_t t=start+1000*i-800+200*k;
            struct timespec end={t/1000,(t%1000)*1000000};
            int rc;
            do rc=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&end,NULL);while(rc==EINTR);
            if(rc || uptime_ms()>=225000)goto aborted;
            if(i>10 && i<=CPU_FINAL)cpu_scan();
#if CPU_CASE>=5
            if(i>=2 && i<=79 && k==2 && !TRACE.error && !http_sample(i-2,t))cpu_stop(107);
#endif
        }
        if(!supervising(CPUSOCK) || active_lighttpd()!=pid)goto aborted;
        if(i>=10 && i<=(CPU_CASE>=5?80U:CPU_FINAL) && cpu_second(i))goto aborted;
    }
    return 1;
aborted:
    cpu_stop(93);
    if(worker_mask)cpu_join();
    return 0;
}

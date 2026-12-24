/* H0 only. Drive the actual rescan and drain routines on a fake clock. */
#define ZONES 17
static unsigned scans, input[S4_CONFIRM], failed, slept;
static int s4_scan(uint32_t *mc,int *skin)
{
    *skin=0;
    assert(scans<S4_CONFIRM);
    for (unsigned i=0;i<ZONES;i++) mc[i]=38000;
    mc[scans]=input[scans];
    return ++scans!=failed;
}
static int delay(unsigned us){slept+=us;return 0;}
static int s4_error(int rc,const char *name){assert(!rc);return rc;}
static void s4_end(const char *k,long long x,long long y,uint64_t t){problem(k,x,y);}
#define usleep delay
#include "../../resident_ram/server_heat.inc"
#undef usleep
#include "thermal.inc"

static void scan(unsigned a,unsigned b,unsigned c,unsigned failure,unsigned expected)
{
    uint32_t mc[ZONES];
    int skin;
    scans=slept=0;
    failed=failure;
    input[0]=a;input[1]=b;input[2]=c;
    assert(thermal(mc,&skin)==!failed && scans==expected);
    assert(slept==(expected-1)*S4_POLL_MS*1000);
}

/* 5 ms Euler integration. Observed policy ranges, continuous ceiling
 * before OPP rounding. No thermal or scheduler time guarantee. */
static void model(int cores,int controlled)
{
    static const unsigned lo[]={307200,633600,806400}, hi[]={1785600,2496000,2841600};
    static const double weights[]={.20,.45,.35};
    unsigned level=0,top=0;
    double initial=cores==1?40000:38600,temp=initial,max=temp;
    for (int t=0;t<5000;t+=5) {
        if (controlled && !(t%S4_POLL_MS)) level=s4_target(level,temp,1,0);
        if(level>top)top=level;
        double heat=0;
        for (int i=0;i<3;i++){
            double f=controlled?s4_ceiling(lo[i],hi[i],level,i==2)/(double)hi[i]:1;
            heat+=(cores==1?(i==2):weights[i])*(.15+.85*f*f);
        }
        double rise=(cores==1?41000:32961)*heat;
        temp+=(initial+rise-temp)*5/(cores==1?200:1154);
        if (temp>max) max=temp;
    }
    printf("model cores=%d controlled=%d peak=%.0f level=%u\n",cores,controlled,max,top);
    assert(controlled?(top && max<S4_CPU_DRAIN_MC):max>=S4_CPU_STOP_MC);
}

static void heat_test(void)
{
    unsigned h=S4_CPU_STOP_MC,d=S4_CPU_DRAIN_MC;
    for(unsigned i=1;i<=4;i++){
        static const unsigned pct[]={100,60,35,15,0};
        int t=S4_FIRST_MC+(i-1)*S4_STEP_MC;
        assert(s4_ceiling(1000,11000,i,0)==1000+100*pct[i]);
        assert(s4_target(0,t-1,1,1)==i-1 && s4_target(0,t,1,1)==i);
        assert(s4_target(i,S4_RELEASE_MC,1,1)==i);
        assert(s4_target(i,S4_RELEASE_MC-1,1,0)==i);
        assert(s4_target(i,S4_RELEASE_MC-1,1,1)==i-1);
    }
    assert(s4_target(0,38000,0,1)==4);
    assert(s4_ceiling(300000,3000000,0,1)==S4_PRIME_KHZ);
    assert(s4_ceiling(300000,S4_PRIME_KHZ-1,0,1)==S4_PRIME_KHZ-1);
    scan(h-1,h,h,0,1);
    scan(h,h-1,h,0,2);
    scan(h,h,h-1,0,3);
    for(unsigned bad=1;bad<=3;bad++)scan(h,h,h,bad,bad);
    assert(!life->slot_heat);
    life->slot_state=1;
    assert(!heat_close(d) && !heat_close(d) && !heat_close(d-1));
    assert(!heat_close(d) && !heat_close(d) && !heat_close(d) && !life->slot_heat);
    stamp+=S4_POLL_MS;
    assert(!heat_close(d) && !life->slot_heat);
    stamp+=S4_POLL_MS;
    life->last_cpu=stamp;
    assert(!heat_close(d) && life->slot_heat==d && service_live());
    life->heat_at=stamp-S4_DRAIN_MS+1;
    assert(!heat_close(d) && service_live());
    life->slot_state=2;
    assert(heat_close(d-1) && life->slot_stop && value==d && bound==d);
    life->slot_state=1;
    life->slot_stop=0;
    life->heat_at--;
    assert(!service_live() && !strcmp(label,"cpu_drain_ms") && value==bound && bound==S4_DRAIN_MS);
    assert(heat_close(d) && life->slot_stop && value==d && bound==d);
    life->slot_stop=0;
    life->heat_at=stamp;
    scan(h,h,h,0,3);
    assert(!service_live() && !strcmp(label,"cpu_max_mc") && value==h && bound==h);
    assert(!request_disk_stop(stamp+1));
    life->slot_heat=life->slot_stop=life->slot_state=0;
    model(1,0);model(1,1);model(8,0);model(8,1);
}

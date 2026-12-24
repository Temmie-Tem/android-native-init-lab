/* Values used by the storage worker. The independent RAM return owner
 * remains responsible for its own earlier safety stops. */
static int problem(const char *,long long,long long);
static int service_live(void)
{
    uint64_t health=life->health, cpu=life->last_cpu, ping=life->last_ping;
    uint64_t gauge=life->gauge_end, lan=life->lan, usb=life->usb;
    int battery=life->battery,peak=life->peak;
    uint64_t now=now_ms();
#define SLOT_TEST(t,k,x,y) do { if (!(t)) { problem(k,x,y);return 0; } } while(0)
#define SLOT_AGE(k,x,y) SLOT_TEST(fresh(x,now,y),k,x?(long long)now-(long long)x:-1,y)
    SLOT_TEST(proof.epoch && proof.epoch==life->epoch,"epoch",life->epoch,proof.epoch);
    SLOT_TEST(life->armed,"armed",0,1);
    SLOT_TEST(life->permitted,"permit",0,1);
    SLOT_TEST(!life->done,"done",1,0);
#if defined(SERVER6) || defined(SERVER7)
    int heat=life->slot_heat;
    SLOT_TEST(heat<S4_CPU_STOP_MC,"cpu_max_mc",heat,S4_CPU_STOP_MC);
    if (heat) {
        uint64_t at=life->heat_at, t=now_ms();
        SLOT_TEST(fresh(at,t,S4_DRAIN_MS),"cpu_drain_ms",t-at,S4_DRAIN_MS);
    }
#endif
    SLOT_TEST(!life->stopped,"stopped",1,0);
    SLOT_TEST(!life->failed,"failed",1,0);
    SLOT_TEST(!life->returning,"returning",1,0);
    SLOT_TEST(battery>=0,"battery_min_mc",battery,0);
    SLOT_TEST(battery<45000,"battery_max_mc",battery,45000);
    SLOT_TEST(peak>0,"cpu_min_mc",peak,0);
    SLOT_TEST(peak<S4_STORAGE_STOP,"cpu_max_mc",peak,S4_STORAGE_STOP);
    SLOT_AGE("health_ms",health,5000);
    SLOT_AGE("cpu_ms",cpu,750);
    SLOT_AGE("gauge_ms",gauge,35000);
    SLOT_AGE("ping_ms",ping,15000);
#ifndef SLOT_SERVICE
    SLOT_AGE("lan_ms",lan,90000);
#else
    (void)lan; /* server5 supports an authenticated USB-only interval */
#endif
    SLOT_AGE("usb_ms",usb,330000);
#undef SLOT_AGE
#undef SLOT_TEST
    return 1;
}

static int wait_epoch(uint64_t offset)
{
    uint64_t at=proof.epoch+offset;
    struct timespec ts={at/1000,(at%1000)*1000000};
    int err=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL);
    if (err) return problem("epoch_timer",err,0);
    uint64_t elapsed=now_ms()-proof.epoch;
    if (elapsed>=600000) return problem("start_ms",elapsed,600000);
    return !service_live();
}

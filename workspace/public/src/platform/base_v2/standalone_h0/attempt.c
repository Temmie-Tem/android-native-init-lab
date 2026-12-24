/* Offline fixture only. No handset path, charge, watchdog or reset operations.
 * The test's only backing file lives on a disposable virtio ext4 filesystem. */
#define _GNU_SOURCE
#include "../detached_h0/model.h"
#include "../resident_ram/server_heat.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum { FRESH, FIRST, SECOND, RESCUED, HANDOFF };
enum { TOTAL = 4, TAG = 0x53423541 };
struct state { uint32_t generation, phase, total, tag; };
/* Fixed little-endian fixture. Copies and complements detect torn sectors.
 * This does not authenticate a writer or protect against rollback. */
struct page { struct state copy[BLOCK / sizeof(struct state)]; };
_Static_assert(sizeof(struct page)==BLOCK, "page");
struct pair { struct page page[2]; };

static _Noreturn void refuse(const char *name, int64_t value, int64_t limit)
{
    printf("HOLD check=%s value=%"PRId64" limit=%"PRId64"\n",name,value,limit);
    exit(2);
}

static void expect(const char *name, int64_t value, int64_t limit)
{
    if (value!=limit) refuse(name,value,limit);
}

static void encode(struct page *p, struct state s)
{
    for (unsigned i=0;i<BLOCK/sizeof s;i+=2) {
        p->copy[i]=s;
        p->copy[i+1]=(struct state){~s.generation,~s.phase,~s.total,~s.tag};
    }
}

static int allowed(struct state a, struct state b)
{
    if (a.generation==UINT32_MAX || b.generation!=a.generation+1) return 0;
    if (a.phase==HANDOFF) return 0;
    if (a.phase==RESCUED) return b.phase==HANDOFF && b.total==a.total;
    if (b.phase==RESCUED) return b.total==a.total;
    if (b.phase==FRESH)
        return b.total==a.total && (a.phase==FIRST || a.phase==SECOND ||
                                    (!a.generation && !a.total && a.phase==FRESH));
    return a.phase<SECOND && b.phase==a.phase+1 && a.total<TOTAL && b.total==a.total+1;
}

static int valid(const struct pair *p, struct state *latest)
{
    struct page canonical;
    for (unsigned i=0;i<2;i++) {
        struct state s=p->page[i].copy[0];
        if (s.tag!=TAG || (s.generation&1)!=i || s.phase>HANDOFF ||
            s.total>TOTAL || (s.phase<=SECOND && s.phase>s.total)) return 0;
        encode(&canonical,s);
        if (memcmp(&p->page[i],&canonical,BLOCK)) return 0;
    }
    int n=p->page[1].copy[0].generation>p->page[0].copy[0].generation;
    *latest=p->page[n].copy[0];
    return allowed(p->page[1-n].copy[0],*latest);
}

static void provision(struct pair *p)
{
    for (unsigned i=0;i<2;i++) encode(&p->page[i],(struct state){i,FRESH,0,TAG});
}

static struct state choose(struct state s, int root_failed)
{
    if (s.phase==HANDOFF) refuse("handoff_spent",1,0);
    if (s.generation==UINT32_MAX) refuse("generation_lt",s.generation,UINT32_MAX);
    ++s.generation;
    if (s.phase==RESCUED) s.phase=HANDOFF;
    else if (root_failed || s.phase==SECOND || s.total==TOTAL) s.phase=RESCUED;
    else { ++s.phase; ++s.total; }
    return s;
}

static void selftest(void)
{
    struct pair p;
    provision(&p);
    struct state s;
    expect("seed",valid(&p,&s),1);
    unsigned edges=0;
    /* A torn debit, clear, rescue or terminal update must be old, new or invalid. */
    for (;;) {
        struct state next=choose(s,0);
        if (s.phase==SECOND && s.total==2) {
            next.phase=FRESH;
            next.total=s.total;
        }
        struct page *slot=&p.page[next.generation&1],saved=*slot,proposed;
        encode(&proposed,next);
        for (unsigned n=0;n<BLOCK;n++) {
            struct state got;
            *slot=saved;
            memcpy(slot,&proposed,n);
            if (valid(&p,&got) && memcmp(&got,&s,sizeof s) && memcmp(&got,&next,sizeof next))
                refuse("torn_prefix",n,BLOCK);
        }
        *slot=proposed;
        expect("next",valid(&p,&s),1);
        expect("exact",memcmp(&s,&next,sizeof s),0);
        ++edges;
        if (s.phase==HANDOFF) break;
        if (edges>7) refuse("edges",edges,7);
    }
    expect("edge_count",edges,7);
    expect("total_starts",s.total,TOTAL);
    printf("H0 prefixes=%u PASS\n",edges*BLOCK);
}

#ifdef FIXTURE_SEED
int main(void)
{
    struct pair p;
    provision(&p);
    selftest();
    int f=open("pages",O_CREAT|O_EXCL|O_WRONLY,0600);
    if (f<0) refuse("seed_open",errno,0);
    expect("seed_bytes",write(f,&p,sizeof p),sizeof p);
    expect("seed_close",close(f),0);
}
#else
#ifndef __aarch64__
#error arm64 guest only
#endif

static struct state read_state(int fd)
{
    struct pair p;
    struct state s;
    expect("pair_bytes",pread(fd,&p,sizeof p,0),sizeof p);
    expect("canonical_pair",valid(&p,&s),1);
    return s;
}

static _Noreturn void cut(const char *where)
{
    printf("CUT %s\n",where);
    for (;;) pause();
}

static void publish(int fd, struct state old, struct state next, int tear)
{
    struct page proposed;
    expect("transition",allowed(old,next),1);
    struct state before=read_state(fd);
    expect("owner_generation",before.generation,old.generation);
    expect("owner_match",memcmp(&before,&old,sizeof old),0);
    encode(&proposed,next);
    size_t bytes=tear ? BLOCK/2 : BLOCK;
    expect("write_bytes",pwrite(fd,&proposed,bytes,(next.generation&1)*BLOCK),bytes);
    expect("data_sync",fdatasync(fd),0);
    if (tear) cut("half_page");
    expect("evict",posix_fadvise(fd,0,0,POSIX_FADV_DONTNEED),0);
    struct state after=read_state(fd);
    expect("readback",memcmp(&after,&next,sizeof next),0);
    printf("DURABLE generation=%u phase=%u starts=%u\n",after.generation,after.phase,after.total);
}

/* The production collector owns the multi-sweep decision. These are
 * confirmed peaks, not independent re-samples of a stored temperature. */
static void check_health(struct health h)
{
    if (!h.sensors_ok) refuse("sensor_valid",0,1);
    if (h.battery_age_ms<0) refuse("gauge_age_ms_min",h.battery_age_ms,0);
    if (h.battery_age_ms>=35000) refuse("gauge_age_ms_lt",h.battery_age_ms,35000);
    if (h.battery_mc>=45000) refuse("battery_mc_lt",h.battery_mc,45000);
    if (h.displayed_soc<=35) refuse("soc_gt",h.displayed_soc,35);
    if (h.cpu_mc>=S4_CPU_STOP_MC) refuse("cpu_mc_lt",h.cpu_mc,S4_CPU_STOP_MC);
    if (h.cpu_mc>=S4_CPU_DRAIN_MC) refuse("drain_mc_lt",h.cpu_mc,S4_CPU_DRAIN_MC);
    if (h.probe_age_ms>=5000) refuse("local_probe_ms_lt",h.probe_age_ms,5000);
}

/* Recorded temperatures and SOC. CPU/probe ages and 1 Hz ticks are simulated.
 * This checks the supervisor decisions, not the original sampling cadence. */
static void history(int replay, int stale)
{
    FILE *f=fopen(replay?"/samples":"/first","r");
    if (!f) refuse("samples",errno,0);
    struct health h={.sensors_ok=1};
    unsigned tick=0;
    for (;;) {
        if (replay || tick%30==0) {
            int fields=fscanf(f,"%d %d %d %"SCNd64,&h.cpu_mc,&h.battery_mc,
                              &h.displayed_soc,&h.battery_age_ms);
            if (replay && fields==EOF) break;
            expect("sample_fields",fields,4);
        } else h.battery_age_ms+=1000;
        if (stale && tick==DWELL_S-1) h.probe_age_ms=5000;
        check_health(h);
        if (!replay && tick==DWELL_S) break;
        tick++;
    }
    expect("sample_io",ferror(f),0);
    if (replay && !tick) refuse("samples_min",0,1);
    printf("H0 %s=%u PASS\n",replay?"samples":"healthy_s",tick);
    fclose(f);
}

int main(int argc,char **argv)
{
    setbuf(stdout,NULL);
    expect("arguments",argc,2);
    expect("vm_marker",access("/detached-vm",F_OK),0);
    const char *mode=argv[1];
    if (!strcmp(mode,"test")) { selftest(); history(1,0); return 0; }
    struct health h={.sensors_ok=1,.cpu_mc=42000,.battery_mc=33000,.displayed_soc=99};
    if (!strcmp(mode,"run31")) {
        h.cpu_mc=65700;
        expect("cooling_step",s4_target(0,h.cpu_mc,1,0),4);
    }
    if (!strcmp(mode,"drain")) h.cpu_mc=S4_CPU_DRAIN_MC;
    if (!strcmp(mode,"hot")) h.cpu_mc=S4_CPU_STOP_MC;
    if (!strcmp(mode,"empty")) h.displayed_soc=35;
    if (!strcmp(mode,"lost")) h.sensors_ok=0;
    check_health(h);
    int fd=open("/root/pages",O_RDWR|O_NOFOLLOW|O_CLOEXEC);
    if (fd<0) refuse("record_open",errno,0);
    struct stat st;
    expect("record_stat",fstat(fd,&st),0);
    expect("regular",S_ISREG(st.st_mode),1);
    expect("links",st.st_nlink,1);
    expect("record_size",st.st_size,2*BLOCK);
    struct state old=read_state(fd);
    if (!strcmp(mode,"finish")) {
        FILE *ticket=fopen("/run/ticket","r");
        unsigned generation,total;
        if (!ticket) refuse("rescue_ticket",errno,0);
        expect("ticket_fields",fscanf(ticket,"%u %u",&generation,&total),2);
        fclose(ticket);
        expect("rescue_phase",old.phase,RESCUED);
        expect("rescue_generation",old.generation,generation);
        expect("rescue_starts",old.total,total);
    }
    struct state s=choose(old,!strcmp(mode,"rootfail"));
    if (s.phase==RESCUED)
        printf("REFUSE check=%s value=%u limit=%u\n",
               old.phase==SECOND?"spent_lt":old.total==TOTAL?"starts_lt":"root_ready",
               old.phase==SECOND?old.phase:old.total==TOTAL?old.total:0,
               old.phase==SECOND?TRIES:old.total==TOTAL?TOTAL:1);
    publish(fd,old,s,!strcmp(mode,"tear"));
    if (s.phase==HANDOFF) { puts("H0 DOWNLOAD"); return 0; }
    if (s.phase==RESCUED) {
        FILE *ticket=fopen("/run/ticket","wx");
        if (!ticket) refuse("ticket_open",errno,0);
        if (fprintf(ticket,"%u %u",s.generation,s.total)<0) refuse("ticket_write",errno,0);
        expect("ticket_close",fclose(ticket),0);
        puts("H0 RAM_RESCUE");
        return 3;
    }
    if (!strcmp(mode,"post-sync")) cut("before_dispatch");
    printf("H0 START %u\n",s.phase);
    if (!strcmp(mode,"hang")) cut("after_start");
    if (!strcmp(mode,"healthy") || !strcmp(mode,"stale") || !strcmp(mode,"tear-clear")) {
        history(0,!strcmp(mode,"stale"));
        struct state next=s;
        next.phase=FRESH;
        next.generation++;
        publish(fd,s,next,!strcmp(mode,"tear-clear"));
        puts("H0 CLEARED");
    }
    return 0;
}
#endif

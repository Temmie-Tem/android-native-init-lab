/* ARM64 H0. The real kick and disarm functions use a counting sink.
 * No watchdog node or device ioctl is available to the test. */
#define _GNU_SOURCE
#define SOAK_DURATION 43200
#include <assert.h>
#include <arpa/inet.h>
#include <fcntl.h>
#include <linux/watchdog.h>
#include <poll.h>
#include <setjmp.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "meter.h"
#include "guardian.inc"

enum { ACTIVE, DISABLED };
/* Model watchdog_dev.c: a nonempty write always pings, including 'V'.
 * Release of an active descriptor without successful stop pings too. */
static struct calls {
    unsigned writes, ioctls, closes, pings, disables, verified;
    int disabled, allow_release, fail_disable, fail_status;
} io;
static uint64_t stamp;
static uint64_t radio_until;
static jmp_buf parked;
static uint64_t now_ms(void) { return stamp; }

/* Feed production respond() correctly authenticated frames, including
 * replays and an in-flight response crossing the silence deadline. */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "s22plus_fyg8_max77705_result_parser.inc.c"
#pragma GCC diagnostic pop
static unsigned char apt_key[32];
#include "mac.inc"
static char request[160];
static unsigned send_delay, sent_bytes;
static ssize_t transmit(size_t n)
{
    stamp+=send_delay;
    send_delay=0;
    sent_bytes+=n;
    return n;
}
#define setsockopt(fd,level,name,value,size) ((void)(value),0)
#define recv(fd,dst,n,flags) (memcpy(dst,request,n),(ssize_t)(n))
#define send(fd,data,n,flags) transmit(n)
#include "wire.inc"
#undef send
#undef recv
#undef setsockopt

static int contact_at(uint64_t at, char op, unsigned due, unsigned cursor, unsigned delay)
{
    unsigned char signed_slot[TOKEN+4], tag[32];
    int n=snprintf(request,sizeof request,"GET /%c/%08x/%032x/",op,cursor,due+1);
    assert(n==PREFIX+TOKEN+1);
    if (due&0x80000000u) request[n-1]='!';
    memcpy(signed_slot,request+PREFIX,TOKEN);
    uint32_t slot=htonl(due);
    memcpy(signed_slot+TOKEN,&slot,4);
    apt_mac(signed_slot,sizeof signed_slot,tag);
    for (unsigned j=0;j<32;j++) n+=snprintf(request+n,3,"%02x",tag[j]);
    n+=snprintf(request+n,sizeof request-n," HTTP/1.0\r\n\r\n");
    assert(n==REQUEST);
    stamp=at;
    sent_bytes=0;
    send_delay=delay;
    return respond(-1,op=='H'||op=='W');
}
static int in_window(uint64_t prev, uint64_t now)
{
    return now<43360000 && now>=prev && now-prev<15000;
}
static int sink(int fd, unsigned long op, int *arg)
{
    assert(fd==-2);
    io.ioctls++;
    if (op==WDIOC_KEEPALIVE) {
        assert(*arg==0);
        io.pings++;
        return 0;
    }
    assert(op==WDIOC_SETOPTIONS && *arg==WDIOS_DISABLECARD);
    io.disables++;
    if (io.fail_disable) return -1;
    io.disabled=1;
    return 0;
}
static ssize_t counted_write(int fd, const void *data, size_t count)
{
    assert(fd==-2 && data);
    io.writes++;
    if (count) {
        io.pings++;
        io.allow_release=memchr(data,'V',count)!=NULL;
    }
    return count;
}
static int release(int fd)
{
    assert(fd==-2);
    io.closes++;
    if (io.allow_release && !io.fail_disable) io.disabled=1;
    if (!io.disabled) io.pings++;
    return 0;
}
static int status(int stage)
{
    if (stage==ACTIVE) return !io.disabled;
    assert(stage==DISABLED && io.disabled && !io.closes);
    io.verified++;
    return !io.fail_status;
}
static _Noreturn void park(int reason) { longjmp(parked,reason); }
#define ioctl sink
#define write counted_write
#define close release
#define read_state(ctl,stage,step,previous,now) status(stage)
#include "stop.inc"
#include "coordinator.inc"

static struct life state;
static struct meter meter;
static void reset(void)
{
    life=&state;
    state=(struct life){.armed=1,.permitted=1,.epoch=60000,
                        .last_ping=165000,.last_cpu=170000,.gauge_end=160000,
                        .battery=44900,.peak=42000,.usb=160000,.lan=160000};
    meter=(struct meter){.expiry=900};
    radio_until=UINT64_MAX;
    ready=1;
    next_h=pulled=0;
    complete_at=0;
    stamp=170000;
}
static void expect_park(int reason)
{
    assert(reason==71 || reason==72);
    assert(life->armed && life->stopped);
    assert(!io.writes && !io.ioctls && !io.closes && !io.pings);
}

/* Run the real loop to the next sleep or through its actual cleanup.
 * The mocked radio read can itself cross the absolute silence fence. */
static unsigned thermal_delay;
#define thermal(...) (stamp+=thermal_delay,1)
#define waitpid(...) 0
#define lease_info(...) 1
#define select_long_timer() 1
#define read_radio(...) (stamp+=delay,1)
#define events(...) ((void)0)
static int run_tick(uint64_t when, uint64_t contact, int temperature, unsigned delay, char late)
{
    reset();
    io=(struct calls){0};
    life->lan=contact;
    life->battery=temperature;
    stamp=when;
    uint64_t start=74960, previous=late=='U'?405100:165000, last=stamp-200, sample_at=194960;
    life->epoch=start;
    life->last_cpu=last;
    life->last_ping=previous;
    if (late) {
        life->usb=80050;
        life->gauge_end=late=='U'?374960:134960;
        life->head=late=='U'?12:4;
        pulled=1;
        next_h=late=='U'?360:60;
        stamp=last;
        assert(within_limits(&meter,NULL));
        if (late=='U') {
            sample_at=434960;
            life->lan=409995; /* grant the reviewer the most recent H */
            assert(!contact_at(410055,'U',300,1,0) && life->usb==80050);
        } else {
            assert(!contact_at(169995,'H',60,1,0) && life->lan==79990);
        }
        assert(life->stopped);
        stamp=when;
    }
    int fd=-2, skin=30000, result=70;
    unsigned pings=19;
    struct meter m=meter;
    uint32_t zones[ZONES];
    for (unsigned n=0;n<ZONES;n++) zones[n]=42000;
    int reason=setjmp(parked);
    if (reason) {
        expect_park(reason);
        assert(life->last_ping==previous);
        return 0;
    }
#include "tick.inc"
}
#undef close
#undef write
#undef ioctl

static int tick(uint64_t when, uint64_t contact, int temperature, unsigned delay)
{
    return run_tick(when,contact,temperature,delay,0);
}

static void wire_cases(void)
{
    assert(!run_tick(170000,79990,44900,0,'H'));
    assert(!run_tick(410100,320010,44900,0,'U'));
    puts("late H 169995 and U 410055: stopped, armed, no descriptor activity");
    reset();
    life->lan=life->usb=life->epoch=60000;
    life->head=1;
    assert(contact_at(65000,'H',0,0,0)=='H' && sent_bytes);
    assert(!contact_at(65001,'H',0,0,0) && life->lan==65000);
    assert(contact_at(65002,'U',0,0,0)=='U');
    assert(!contact_at(65003,'U',0,0,0) && life->usb==65002);
    life->head=3;
    assert(!contact_at(125000,'H',0,0,0) && !sent_bytes); /* old slot MAC */
    assert(!contact_at(125001,'H',60,0,0) && life->lan==65000); /* stale cursor */
    assert(contact_at(125002,'H',60,1,500)=='H' && life->lan==125002); /* receipt, not send time */
    assert(!contact_at(125503,'U',60,1,0) && life->usb==65002); /* unscheduled */
    assert(!contact_at(215002,'H',120,1,0) && life->stopped); /* equality */
    life->lan=215002;
    assert(!contact_at(215003,'H',120,1,0) && life->stopped && life->lan==215002);
    /* Both controls have current heads, cursors and slot signatures.
     * Deferring the send across the old limit must still latch expiry. */
    reset();
    life->epoch=life->lan=80000;
    life->head=3;
    next_h=60;
    pulled=1;
    assert(contact_at(169999,'H',60,1,0)=='H');
    reset();
    life->epoch=80000;
    life->lan=80001;
    life->head=3;
    next_h=60;
    pulled=1;
    assert(!contact_at(169999,'H',60,1,2) && sent_bytes && life->stopped && life->lan==80001);
    reset();
    life->epoch=80100;
    life->usb=80050;
    life->lan=400000;
    life->head=11;
    next_h=360;
    pulled=1;
    assert(contact_at(410049,'U',300,1,0)=='U');
    reset();
    life->epoch=80100;
    life->usb=80050;
    life->lan=400000;
    life->head=11;
    next_h=360;
    pulled=1;
    assert(!contact_at(410049,'U',300,1,1) && sent_bytes && life->stopped && life->usb==80050);
    reset();
    assert(!contact_at(159999,'H',60,0,0) && life->stopped); /* backwards */
    reset();
    assert(!contact_at(UINT64_MAX,'H',0,0,0) && life->stopped);
    reset();
    life->epoch=life->usb=life->lan=60000;
    life->head=1;
    assert(contact_at(70000,'B',0,0,0)=='B' && life->lan==60000 && life->usb==70000);
    assert(!contact_at(71000,'B',0,0,0) && life->usb==70000);
    life->head=3;
    assert(contact_at(130000,'B',60,1,0)=='B' && life->lan==120000);
    assert(!contact_at(210000,'B',120,3,0) && life->stopped && life->lan==120000);
}

static void no_feed(void)
{
    io=(struct calls){0};
    uint64_t previous=life->last_ping;
    int reason=setjmp(parked);
    if (!reason) {
        assert(!kick(-2,21,previous,&meter));
        finish_watchdog(-2,70,&meter);
        assert(0);
    }
    expect_park(reason);
    assert(life->last_ping==previous);
}

static void completed(void)
{
    reset();
    io=(struct calls){0};
    life->done=1;
    life->head=SOAK_DURATION/30+1;
    stamp=life->epoch+SOAK_DURATION*1000ULL+5000;
    life->usb=life->lan=life->last_cpu=life->gauge_end=stamp;
    life->last_ping=stamp-5000;
    meter.expiry=stamp/1000+60;
}

static void cleanup(int result, int expected)
{
    int reason=setjmp(parked);
    if (!reason) assert(finish_watchdog(-2,result,&meter)==0);
    assert(reason==expected && !io.pings && !io.writes);
    if (!expected) {
        assert(io.ioctls==1 && io.disables==1 && io.verified==1 && io.closes==1);
        assert(!life->armed && !life->stopped);
    } else if (expected==65) {
        assert(io.ioctls==1 && io.disables==1 && !io.closes && life->stopped);
    } else expect_park(reason);
}

int main(void)
{
    /* A lost pidfd is represented by a closing pipe here. A separate
     * system VM witnesses the real guardian exit after promotion. */
    int ends[2];
    assert(pipe(ends)==0);
    guardian_fd=ends[0];
    wire_cases();
    (void)watch_guardian;
    /* Separate negative controls: the held write plus successful release
     * pings once, and so does a plain release of the armed device. */
    assert(counted_write(-2,"V",1)==1 && io.pings==1 && io.writes==1);
    assert(release(-2)==0 && io.pings==1 && io.disabled && io.closes==1);
    io=(struct calls){0};
    assert(release(-2)==0 && io.pings==1 && !io.disabled && io.closes==1);
    assert(tick(169800,79990,44900,0) && !io.pings);
    assert(!tick(169999,79990,44900,0));
    assert(!tick(170000,79990,44900,0));
    printf("170000 through cleanup: writes=%u ioctls=%u closes=%u pings=%u armed=%d\n",
           io.writes,io.ioctls,io.closes,io.pings,life->armed);
    assert(tick(170000,140000,44900,0) && io.ioctls==1 && io.pings==1);
    assert(!tick(170000,140000,45000,0));
    assert(!tick(170000,80001,44900,2));
    thermal_delay=550;
    assert(!tick(170000,140000,44900,0));
    thermal_delay=0;
    reset(); radio_until=stamp; no_feed();
    reset(); life->lan=stamp+1; no_feed();
    reset(); life->gauge_end=stamp+1; no_feed();
    reset(); life->lan=80000; no_feed();
    reset();
    stamp=500000;
    life->last_ping=495000;
    life->lan=life->last_cpu=life->gauge_end=stamp;
    life->usb=stamp-330000;
    no_feed();
    reset(); life->battery=45000; no_feed();
    reset(); life->peak=70000; no_feed();
    reset(); life->failed=1; no_feed();
    reset(); life->done=1; no_feed();
    reset(); life->gauge_end=105000; no_feed();
    reset(); life->last_cpu=169250; no_feed();
    reset(); meter.expiry=170; no_feed();
    reset(); life->returning=1; no_feed();
    completed(); cleanup(0,0);
    completed();
    life->done=0;
    pulled=1431;
    next_h=SOAK_DURATION;
    assert(!contact_at(stamp,'W',SOAK_DURATION,pulled,0) && sent_bytes && life->failed && !life->done);
    no_feed();
    completed();
    life->done=0;
    pulled=1431;
    next_h=SOAK_DURATION;
    assert(contact_at(stamp,'H',SOAK_DURATION,pulled,0)=='H');
    assert(!contact_at(stamp,'U',SOAK_DURATION|0x80000000u,pulled,0) && sent_bytes);
    assert(life->failed && !life->done);
    no_feed();
    completed();
    life->done=0;
    pulled=1431;
    next_h=SOAK_DURATION;
    assert(!contact_at(stamp,'U',SOAK_DURATION,pulled,0) && !life->done);
    assert(contact_at(stamp,'H',SOAK_DURATION,pulled,0)=='H');
    assert(contact_at(stamp,'U',SOAK_DURATION,pulled,0)=='U' && !life->done);
    uint64_t first=life->usb;
    assert(!contact_at(stamp+2500,'U',SOAK_DURATION,1431,0) && sent_bytes && life->usb==first);
    complete_pull();
    assert(!life->done);
    stamp=first+3500;
    life->last_cpu=stamp;
    complete_pull();
    assert(life->done);
    cleanup(0,0);
    completed(); cleanup(70,72);
    completed(); life->head--; cleanup(0,72);
    completed(); life->epoch-=15000; cleanup(0,72);
    completed(); life->last_ping-=10000; cleanup(0,72);
    completed(); life->last_cpu-=750; cleanup(0,72);
    completed(); life->gauge_end-=65000; cleanup(0,72);
    completed(); life->lan-=90000; cleanup(0,72);
    completed(); life->usb-=330000; cleanup(0,72);
    completed(); life->battery=45000; cleanup(0,72);
    completed(); life->failed=1; cleanup(0,72);
    completed(); io.fail_disable=1; cleanup(0,65);
    completed(); io.fail_status=1; cleanup(0,65);
    assert(close(ends[1])==0);
    completed(); cleanup(0,71);
    reset(); no_feed();
    return 0;
}

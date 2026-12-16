/* ARM64 H0. The real kick and disarm functions use a counting sink.
 * No watchdog node or device ioctl is available to the test. */
#define _GNU_SOURCE
#define SOAK_DURATION 43200
#include <assert.h>
#include <fcntl.h>
#include <linux/watchdog.h>
#include <poll.h>
#include <setjmp.h>
#include <stdatomic.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>
#include "meter.h"
#include "guardian.inc"

enum { ACTIVE, DISABLED };
static unsigned feeds, disarms;
static uint64_t stamp;
static jmp_buf parked;
static uint64_t now_ms(void) { return stamp; }
static int in_window(uint64_t prev, uint64_t now)
{
    return now<43360000 && now>=prev && now-prev<15000;
}
static int sink(int fd, unsigned long op, int *arg)
{
    assert(fd==-2 && op==WDIOC_KEEPALIVE && *arg==0);
    feeds++;
    return 0;
}
static int magic(int fd, const char *data, size_t count)
{
    assert(fd==-2 && count==1 && *data=='V');
    disarms++;
    return 1;
}
static void park(int reason) { longjmp(parked,reason); }
#define ioctl sink
#define write magic
#define close(fd) ((fd)!=-2)
#define read_state(...) 1
#include "coordinator.inc"
#undef close

static struct life state;
static struct meter meter;
static void reset(void)
{
    life=&state;
    state=(struct life){.armed=1,.permitted=1,.epoch=60000,
                        .last_ping=165000,.last_cpu=170000,.gauge_end=160000,
                        .battery=44900,.peak=42000,.usb=160000,.lan=160000};
    meter=(struct meter){.expiry=900};
    stamp=170000;
}
static void no_feed(void)
{
    unsigned before=feeds;
    assert(!kick(-2,21,165000,&meter));
    assert(feeds==before && life->last_ping==165000);
}

/* Run one real loop iteration up to the next sleep. No snapshot is due.
 * Model a radio read that can itself cross the absolute silence fence. */
#define thermal(...) 1
#define waitpid(...) 0
#define lease_info(...) 1
#define select_long_timer() 1
#define read_radio(...) (stamp+=delay,1)
#define events(...) ((void)0)
static int tick(uint64_t when, uint64_t contact, int temperature, unsigned delay)
{
    reset();
    feeds=0;
    life->lan=contact;
    life->battery=temperature;
    stamp=when;
    uint64_t start=74960, previous=165000, last=stamp-200, sample_at=194960;
    life->epoch=start;
    life->last_cpu=last;
    int fd=-2, skin=30000, result=70;
    unsigned pings=19;
    struct meter m=meter;
    uint32_t zones[ZONES];
    for (unsigned n=0;n<ZONES;n++) zones[n]=42000;
#include "tick.inc"
        return 1;
    }
    assert(result==70);
    return 0;
}

int main(void)
{
    /* Poll a real closing descriptor. The system VM also exercises the
     * actual pidfd and process exit after successful promotion. */
    int ends[2];
    assert(pipe(ends)==0);
    guardian_fd=ends[0];
    (void)watch_guardian;
    assert(tick(169800,79990,44900,0) && !feeds);
    assert(!tick(169999,79990,44900,0) && !feeds);
    assert(!tick(170000,79990,44900,0) && !feeds);
    assert(tick(170000,140000,44900,0) && feeds==1);
    assert(!tick(170000,140000,45000,0) && !feeds);
    assert(!tick(170000,80001,44900,2) && !feeds);
    reset();
    life->lan=79990;
    no_feed();
    life->lan=80000;
    no_feed();
    life->lan=80001;
    assert(kick(-2,21,165000,&meter) && feeds==1 && life->last_ping==170000);
    reset();
    stamp=500000;
    life->last_ping=495000;
    life->lan=life->last_cpu=life->gauge_end=stamp;
    life->usb=stamp-330000;
    assert(!kick(-2,87,495000,&meter) && feeds==1);
    reset(); life->battery=45000; no_feed();
    reset(); life->peak=70000; no_feed();
    reset(); life->failed=1; no_feed();
    reset(); life->done=1; no_feed();
    reset(); life->gauge_end=105000; no_feed();
    reset(); life->last_cpu=169250; no_feed();
    reset(); meter.expiry=170; no_feed();
    reset(); life->returning=1; no_feed();
    reset();
    assert(close(ends[1])==0);
    no_feed();
    int reason=setjmp(parked);
    if (!reason) { finish_watchdog(-2); assert(0); }
    assert(reason==71 && life->armed && feeds==1 && !disarms);
    return 0;
}

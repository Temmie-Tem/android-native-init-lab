/* Linked into the station PID 1, before the private observer forks. */
#include <stdatomic.h>
#include <sys/mman.h>
#include <sys/timerfd.h>
#include "meter.h"
#include "guardian_prefix.inc"
#include "ram_guard.h"

struct life {
    _Atomic uint64_t gauge_end, last_cpu, last_ping, epoch, lan, usb;
    _Atomic int permitted, armed, failed, done, returning, stopped;
    _Atomic int battery, peak, soc, current;
    _Atomic unsigned head;
    struct sample ring[SLOTS];
};
static struct life *life;

static int fresh(uint64_t old, uint64_t now, uint64_t limit)
{
    return old && now>=old && now-old<limit;
}

static int contacts_live(uint64_t now)
{
    return fresh(life->lan,now,90000) && fresh(life->usb,now,330000);
}

/* PID 1 is the guardian's parent. Retain its exact process identity across
 * the coordinator fork, independently of the one-shot promotion channel.
 * Keep it out of the station relay's fixed descriptor slots. */
static int guardian_fd = -1;
static int watch_guardian(pid_t pid)
{
    int fd=syscall(SYS_pidfd_open,pid,0);
    if (fd<0) return 0;
    guardian_fd=fcntl(fd,F_DUPFD_CLOEXEC,32);
    close(fd);
    return guardian_fd>=0;
}

static int guardian_alive(void)
{
    struct pollfd p={guardian_fd,POLLIN,0};
    return guardian_fd>=0 && poll(&p,1,0)==0 && !life->returning;
}

static struct ram_witness sample_life(void)
{
    return (struct ram_witness){
        .battery_ms=life->gauge_end, .cpu_ms=life->last_cpu, .ping_ms=life->last_ping,
        .battery_mc=life->battery, .peak_mc=life->peak, .permitted=life->permitted,
        .station=life->permitted, .same_boot=life->permitted, .armed=life->armed
    };
}

static void return_owner(int ready_fd)
{
    if (unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)) _exit(70);
    sigset_t blocked;
    sigfillset(&blocked);
    if (sigprocmask(SIG_SETMASK,&blocked,NULL)) _exit(71);
    struct ram_owner owner = {0};
    int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0), one=1;
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path=RETURN_SOCKET};
    if (fd<0 || setsockopt(fd,SOL_SOCKET,SO_PASSCRED,&one,sizeof one) ||
        setsockopt(guard_channel,SOL_SOCKET,SO_PASSCRED,&one,sizeof one) ||
        bind(fd,(struct sockaddr *)&addr,sizeof addr) || !ram_open(&owner) ||
        write(ready_fd,"Y",1)!=1) _exit(72);
    close(ready_fd);
    uint64_t limit=SOAK_EARLY_MS;
    int active=0, observer=-1;
    for (;;) {
        uint64_t t=now_ms();
        int timer=active?owner.alarms.late:owner.alarms.early;
        if (life->stopped || t>=limit || (!active && t>=165000)) break;
        if (active) {
            /* A stuck coordinator cannot keep the long interval alive. */
            struct ram_witness w=sample_life();
            if (t>=w.cpu_ms+2000 || t>=w.ping_ms+15000 || t>=w.battery_ms+90000) break;
#ifndef STATION_VM
            if (!sample_current(&observer,timer)) break;
#endif
        }
        struct pollfd p[]={{timer,POLLIN,0},{fd,POLLIN,0},{guard_channel,POLLIN,0}};
        int n=poll(p,3,1000);
        if (n<0 && errno==EINTR) continue;
        if (n<0 || p[0].revents || now_ms()>=limit) break;
        if (p[1].revents) {
            char op;
            if (p[1].revents!=POLLIN || !command_from(fd,&op,1,1) || op!='D')
                dprintf(2,"SOAK malformed end\n");
            break;
        }
        if (!p[2].revents) continue;
        if (active || p[2].revents!=POLLIN) break;
        if (!owner.child) {
            if (!ram_name(&owner,guard_channel)) break;
            continue;
        }
#ifndef STATION_VM
        if (!sample_current(&observer,timer)) break;
#endif
        struct ram_witness w=sample_life();
        if (!ram_promote(&owner,guard_channel,&w)) break;
        limit=M4_FALLBACK_MS;
        active=1;
        if (send(guard_channel,"Y",1,MSG_NOSIGNAL|MSG_DONTWAIT)!=1) break;
        close(guard_channel);
        guard_channel=-1;
        dprintf(2,"SOAK long %llu\n",(unsigned long long)now_ms());
    }
    life->returning=1;
    if (observer>=0) close(observer);
    close(fd);
#ifdef STATION_VM
    dprintf(2,"SOAK return active=%d armed=%d rows=%u ms=%llu\n",active,life->armed,
            life->head,(unsigned long long)now_ms());
    reboot(RB_POWER_OFF);
    _exit(74);
#else
#include "download.inc"
#endif
}
#include "guardian_end.inc"

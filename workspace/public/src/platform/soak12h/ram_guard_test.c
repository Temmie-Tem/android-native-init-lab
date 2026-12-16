/* Disposable qemu virt or isolated user-mode process only. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#include <time.h>
#include "credential.inc"

static uint64_t age_ms = 70000;
static uint64_t now_ms(void)
{
    if (age_ms) return age_ms;
    struct timespec ts;
    if (clock_gettime(CLOCK_BOOTTIME, &ts)) return UINT64_MAX;
    return ts.tv_sec*1000ULL + ts.tv_nsec/1000000;
}
#define CORE "1 0 0:1 / / rw - rootfs rootfs rw\n2 1 0:2 / /proc rw - proc proc rw\n"
#define SAFE CORE "3 1 0:3 / /sys rw - sysfs sysfs rw\n"
#define BAD SAFE "4 1 8:1 / /data rw - ext4 device rw\n"
#ifdef USER_MODE
/* The host root and host clock are not handset input. */
static int foreign;
static FILE *fixture(const char *path, const char *mode)
{
    if (strncmp(path, "/proc/", 6) || !strstr(path, "/mountinfo")) return NULL;
    if (foreign && strcmp(path, "/proc/1/mountinfo"))
        return fmemopen((void *)BAD, sizeof(BAD)-1, mode);
    return fmemopen((void *)SAFE, sizeof(SAFE)-1, mode);
}
#define fopen fixture
#endif
#include "ram_guard.h"
#undef fopen

#define CHECK(expr) do { if (!(expr)) { dprintf(2, "RAM_FAIL %d %d\n", __LINE__, errno); _exit(1); } } while (0)
static int census(const char *text)
{
    FILE *f = fmemopen((void *)text, strlen(text), "r");
    CHECK(f);
    int ok = ram_mounts(f);
    CHECK(!fclose(f));
    return ok;
}

enum test {
    GOOD, NO_NAME, OLD_B, WRONG_PARENT, WRONG_CHILD, DUPLICATE, CLOSED,
    NO_PERMIT, REENTRY, NO_STATION, NO_ARM, LATE, BEFORE, STALE_CPU,
    STALE_BATTERY, STALE_PING, HOT, CPU_HOT, FUTURE, TIMER_LOSS, WRONG_OP, FOREIGN, COUNT
};

static void trial(enum test which)
{
    int f[2], one = 1, go[2], ack[2];
    CHECK(!socketpair(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC, 0, f));
    CHECK(!setsockopt(f[0], SOL_SOCKET, SO_PASSCRED, &one, sizeof one));
    CHECK(!pipe(go) && !pipe(ack));
    struct ram_owner owner = {0};
    CHECK(ram_open(&owner));
    uint64_t origin = owner.alarms.early_ns - 820*NS_S;
#ifdef USER_MODE
    foreign = which == FOREIGN;
#else
    CHECK(!origin);
    if (which == GOOD) {
        struct timespec start = {.tv_sec=60};
        CHECK(!clock_nanosleep(CLOCK_BOOTTIME, TIMER_ABSTIME, &start, NULL));
    }
#endif
    pid_t child = fork();
    CHECK(child >= 0);
    if (!child) {
        close(f[0]);
#ifndef USER_MODE
        if (which == FOREIGN) {
            CHECK(!unshare(CLONE_NEWNS) && !mount(NULL, "/", NULL, MS_REC|MS_PRIVATE, NULL));
            CHECK(!mkdir("/foreign", 0700) && !mount("none", "/foreign", "mqueue", 0, NULL));
        }
#endif
        char c;
        CHECK(read(go[0], &c, 1) == 1);
        if (which == WRONG_PARENT) {
            struct ram_ready m = {'R', getpid()};
            CHECK(send(f[1], &m, sizeof m, 0) == sizeof m);
        } else if (which != WRONG_CHILD && which != CLOSED) {
            CHECK(send(f[1], which == WRONG_OP ? "B" : "L", 1, 0) == 1);
        }
        close(f[1]);
        CHECK(write(ack[1], "x", 1) == 1);
        CHECK(read(go[0], &c, 1) == 1);
        _exit(0);
    }
    struct ram_ready msg = {which == OLD_B ? 'B' : 'R', child};
    if (which != WRONG_PARENT && which != NO_NAME) {
        CHECK(send(f[1], &msg, sizeof msg, 0) == sizeof msg);
        if (which == DUPLICATE) CHECK(send(f[1], &msg, sizeof msg, 0) == sizeof msg);
    }
    if (which == WRONG_CHILD) CHECK(send(f[1], "L", 1, 0) == 1);
    close(f[1]);
    char c;
    CHECK(write(go[1], "x", 1) == 1 && read(ack[0], &c, 1) == 1);
    struct ram_witness w = {69900, 69900, 69900, 30000, 40000, 1, 1, 1, 1};
    age_ms = 70000;
    switch (which) {
#ifndef USER_MODE
    case GOOD:
        age_ms = 0;
        w.battery_ms = w.cpu_ms = w.ping_ms = now_ms();
        break;
#endif
    case NO_PERMIT: w.permitted = 0; break;
    case REENTRY: w.same_boot = 0; break;
    case NO_STATION: w.station = 0; break;
    case NO_ARM: w.armed = 0; break;
    case BEFORE: age_ms = 59999; w.battery_ms = w.cpu_ms = w.ping_ms = 59900; break;
    case LATE: age_ms = 105000; w.battery_ms = w.cpu_ms = w.ping_ms = 104999; break;
    case STALE_CPU: w.cpu_ms = 69250; break;
    case STALE_BATTERY: w.battery_ms = 5000; break;
    case STALE_PING: w.ping_ms = 60000; break;
    case HOT: w.battery_mc = 45000; break;
    case CPU_HOT: w.peak_mc = 70000; break;
    case FUTURE: w.cpu_ms = 70001; break;
    case TIMER_LOSS: {
        struct itimerspec off = {0};
        CHECK(!timerfd_settime(owner.alarms.early, 0, &off, NULL));
        break;
    }
    default: break;
    }
    int ok = ram_name(&owner, f[0]);
    if (which == DUPLICATE && ok) ok = ram_name(&owner, f[0]);
    if (ok) ok = ram_promote(&owner, f[0], &w);
    CHECK(ok == (which == GOOD));
    CHECK(owner.retired && !ram_promote(&owner, f[0], &w));
    if (ok) {
        CHECK(owner.alarms.phase == SWITCHED && owner.alarms.early == -1 &&
              matching_alarm(owner.alarms.late, origin+43420*NS_S));
        dprintf(2, "RAM_SWITCH %llu\n", (unsigned long long)now_ms());
        CHECK(!wait_pair(&owner.alarms, f[0], boot_ns()));
        close(owner.alarms.late);
    } else {
        CHECK(owner.alarms.late == -1);
        if (which != TIMER_LOSS) CHECK(matching_alarm(owner.alarms.early, origin+820*NS_S));
        close(owner.alarms.early);
    }
    CHECK(write(go[1], "q", 1) == 1);
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status));
    close(f[0]); close(go[0]); close(go[1]); close(ack[0]); close(ack[1]);
    dprintf(2, "RAM_CASE %d %d\n", which, ok);
}

int main(void)
{
    if (getpid() != 1 || getuid() != 0) return 2;
#ifndef USER_MODE
    int out = open("/serial", O_WRONLY);
    CHECK(out >= 0 && dup2(out, 2) == 2);
    CHECK(!mkdir("/proc", 0755) && !mkdir("/sys", 0755));
    CHECK(!mount("proc", "/proc", "proc", MS_NOSUID|MS_NOEXEC, NULL));
    CHECK(!mount("sysfs", "/sys", "sysfs", MS_NOSUID|MS_NOEXEC, NULL));
#endif
    CHECK(census(SAFE) && !census(CORE) && !census(BAD) && !census(SAFE "truncated"));
    CHECK(census(SAFE "4 1 0:4 / /config rw - configfs configfs rw\n"));
    CHECK(!census(SAFE "4 1 0:4 / /other rw - configfs configfs rw\n"));
    CHECK(ram_namespace(1));
    for (unsigned i = 0; i < COUNT; i++) trial(i);
    dprintf(2, "RAM_DONE %d\n", COUNT);
#ifndef USER_MODE
    reboot(RB_POWER_OFF);
#endif
    return 0;
}

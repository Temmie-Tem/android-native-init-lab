/* Prospective Linux timer handoff. No device entry, platform or reboot calls.
 * The two one-shot deadlines are absolute in the same BOOTTIME epoch.
 * Only the timer owner manipulates these descriptors. No renewal operation. */
#ifndef SOAK_GUARD_H
#define SOAK_GUARD_H
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <sys/timerfd.h>
#include <unistd.h>

#define NS_MS UINT64_C(1000000)
#define NS_S UINT64_C(1000000000)

static uint64_t boot_ns(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_BOOTTIME, &ts)) return UINT64_MAX;
    return (uint64_t)ts.tv_sec * NS_S + (uint64_t)ts.tv_nsec;
}

struct deadline_pair {
    int early, late;
    uint64_t early_ns, late_ns;
    enum { EMPTY, SHORT_ARMED, BOTH_ARMED, VERIFIED, SWITCHED, STOPPED } phase;
};

static int fixed_alarm(uint64_t when)
{
    struct itimerspec it = {.it_value = { .tv_sec = when / NS_S, .tv_nsec = when % NS_S }};
    int fd = timerfd_create(CLOCK_BOOTTIME, TFD_CLOEXEC | TFD_NONBLOCK);
    if (fd < 0) return -1;
    if (boot_ns() >= when || timerfd_settime(fd, TFD_TIMER_ABSTIME, &it, NULL)) {
        close(fd);
        return -1;
    }
    return fd;
}

static int matching_alarm(int fd, uint64_t deadline)
{
    struct itimerspec value;
    uint64_t before = boot_ns();
    if (fd < 0 || before >= deadline || timerfd_gettime(fd, &value)) return 0;
    uint64_t after = boot_ns();
    uint64_t left = (uint64_t)value.it_value.tv_sec * NS_S + value.it_value.tv_nsec;
    return !value.it_interval.tv_sec && !value.it_interval.tv_nsec &&
           after >= before && after < deadline && left &&
           left <= deadline - before && left >= deadline - after;
}

static int stop_pair(struct deadline_pair *p)
{
    p->phase = STOPPED;
    return 0;
}

static int start_pair(struct deadline_pair *p, uint64_t early, uint64_t late)
{
    if (p->phase != EMPTY || early >= late || late == UINT64_MAX) return stop_pair(p);
    p->early_ns = early;
    p->late_ns = late;
    p->late = -1;
    p->early = fixed_alarm(early);
    if (!matching_alarm(p->early, early)) return stop_pair(p);
    p->phase = SHORT_ARMED;
    return 1;
}

static int arm_shadow(struct deadline_pair *p)
{
    if (p->phase != SHORT_ARMED || !matching_alarm(p->early, p->early_ns))
        return stop_pair(p);
    p->late = fixed_alarm(p->late_ns);
    if (p->late < 0) return stop_pair(p);
    p->phase = BOTH_ARMED;
    return 1;
}

static int verify_shadow(struct deadline_pair *p)
{
    if (p->phase != BOTH_ARMED || !matching_alarm(p->late, p->late_ns) ||
        !matching_alarm(p->early, p->early_ns)) return stop_pair(p);
    p->phase = VERIFIED;
    return 1;
}

static int switch_pair(struct deadline_pair *p)
{
    if (p->phase != VERIFIED || !matching_alarm(p->late, p->late_ns) ||
        !matching_alarm(p->early, p->early_ns)) return stop_pair(p);
    /* The shadow already exists. If the old alarm matured during close,
     * report a stop, including a delayed wakeup on either side of close. */
    int old = p->early;
    p->early = -1;
    if (close(old) || !matching_alarm(p->late, p->late_ns) ||
        boot_ns() >= p->early_ns) return stop_pair(p);
    p->phase = SWITCHED;
    return 1;
}

/* Poll alarm(s) and controller together. Timer expiry always takes priority. */
static int wait_pair(struct deadline_pair *p, int control, uint64_t freshness)
{
    if (p->phase == EMPTY || p->phase == STOPPED) return stop_pair(p);
    uint64_t end = p->phase == SWITCHED ? p->late_ns : p->early_ns;
    if (freshness < end) end = freshness;
    for (;;) {
        uint64_t now = boot_ns();
        if (now >= end) return stop_pair(p);
        struct pollfd f[] = {{p->early, POLLIN, 0}, {p->late, POLLIN, 0},
                             {control, POLLIN, 0}};
        uint64_t ms = (end - now - 1) / NS_MS + 1;
        int rc = poll(f, 3, ms > 1000 ? 1000 : (int)ms);
        if (rc < 0 && errno == EINTR) continue;
        if (rc < 0 || f[0].revents || f[1].revents || boot_ns() >= end)
            return stop_pair(p);
        if (f[2].revents) {
            if (f[2].revents != POLLIN) return stop_pair(p);
            return 1;
        }
    }
}
#endif

// SPDX-License-Identifier: MIT
/* H0 only. A second thread of PID 1 owns one absolute deadline and asks
 * Samsung for Download once, even if the main thread is stuck in USB, I2C or
 * mount work. The kernel store checks the init process, board and PM8150 PON,
 * writes the same reason as stock `reboot download` and verifies it by
 * readback. Any refusal leaves the phone running for the physical keys.
 *
 * The thread shares the main thread's TLS, so use no allocation, stdio or
 * libc locks here, only system calls and its own stack. */
#include <linux/reboot.h>
#include <sched.h>
#include <sys/syscall.h>
#include <time.h>

#define RETURN_S 150
#define SLOT_S 6
#define PON_ROOT "/sys/bus/platform/drivers/qcom-pon/"

/* The return time also carries one result, because the December 23 trial
 * showed a working return but no USB and no surviving RAM record. The main
 * thread sets this before 140 s. The phone returns at 150 + 6 * slot seconds.
 *  0       main thread never finished, 1 it stopped early (no UDC, gadget)
 *  2..13   1 + route_result, except the groups below
 * 14..18   SE0 not registered, first failing word 0..4
 * 19       SE0 registered but the adapter was unusable
 * 20..23   switch verified on USB, 24..27 already on USB; plus UDC state
 *          0 not attached, 1 configured, 2 any other, 3 unreadable
 * 28..33   connection check refused: 0 UDC state, 1 bus read, 2 BC status,
 *          3 CC state, 4 CC fault flags (5 was pending interrupts) */
static volatile unsigned return_slot;

struct dent64 {
    unsigned long long ino, off;
    unsigned short len;
    unsigned char type;
    char name[];
};

static void return_note(const char *stage)
{
    char line[160] = WITNESS " stage=";
    size_t at = strlen(line), n = strlen(stage);
    memcpy(line + at, stage, n);
    line[at + n] = '\n';
    (void)!write(STDERR_FILENO, line, at + n + 1);
}

/* Return the single driver device offering the store, or -1. */
static int open_store(const char **why)
{
    _Alignas(struct dent64) char buf[2048];
    int found = -1, dir = open(PON_ROOT, O_RDONLY | O_DIRECTORY | O_CLOEXEC);

    *why = "NO_PON";
    if (dir < 0) return -1;
    for (;;) {
        long n = syscall(SYS_getdents64, dir, buf, sizeof buf);
        if (n <= 0) break;
        for (long at = 0; at < n;) {
            const struct dent64 *e = (const void *)(buf + at);
            size_t len = strlen(e->name);
            char path[320] = PON_ROOT;
            at += e->len;
            if (e->name[0] == '.' || len > 200) continue;
            memcpy(path + sizeof PON_ROOT - 1, e->name, len);
            memcpy(path + sizeof PON_ROOT - 1 + len, "/y2q_download", 14);
            int fd = open(path, O_WRONLY | O_CLOEXEC);
            if (fd < 0) continue;
            if (found >= 0) {
                close(fd);
                close(found);
                close(dir);
                *why = "AMBIGUOUS_PON";
                return -1;
            }
            found = fd;
        }
    }
    close(dir);
    return found;
}

static int return_thread(void *unused)
{
    struct timespec until = {RETURN_S - 10, 0};
    struct timespec rest = {RETURN_S, 0};
    const char *why;
    long r;

    (void)unused;
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &until, NULL) == EINTR)
        ;
    until.tv_sec = RETURN_S + SLOT_S * (return_slot < 34 ? return_slot : 0);
    while ((r = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &until, NULL)) == EINTR)
        ;
    if (r) /* late, never early */
        while (nanosleep(&rest, &rest) && errno == EINTR)
            ;
    int fd = open_store(&why);
    if (fd < 0) {
        return_note(why);
        return 0;
    }
    if (write(fd, "download\n", 9) != 9) {
        return_note("REASON_NOT_VERIFIED");
        return 0;
    }
    syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART2, "download");
    return_note("RESTART_RETURNED");
    return 0;
}

/* Before any mount or device access. Without it there is no timed return,
 * so do not start the experiment. */
static int arm_return(void)
{
    static _Alignas(16) char stack[16384];
    return clone(return_thread, stack + sizeof stack, CLONE_VM | CLONE_FS | CLONE_FILES |
                 CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM, NULL) < 0 ? errno : 0;
}

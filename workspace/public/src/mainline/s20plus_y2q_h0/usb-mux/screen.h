// SPDX-License-Identifier: MIT
/* H0 only, opt-in. A third thread of PID 1 copies the stage lines and the mux
 * state to the kernel log, which the framebuffer console draws. It only reads
 * what the main thread already knows: no bus, mux or USB access. "return" is
 * when the return thread will ask for Download if the slot stays as shown.
 *
 * Drawing can be slow or stop. The main and return threads therefore never
 * write to a console. Their stderr is a pipe that loses text when full.
 *
 * All threads share one TLS block, so use no allocation, stdio, locks or errno
 * here. Every system call goes through raw(). */
#include <poll.h>

#define QUIET_MS 1000	/* a new state must hold this long before it is drawn */
#define BEAT_MS 30000	/* repeat the state, so a live screen visibly changes */

static int screen_pipe[2];

static long raw(long n, long a, long b, long c, long d, long e)
{
    register long x8 __asm__("x8") = n;
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    register long x4 __asm__("x4") = e;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4)
                     : "memory", "cc");
    return x0;
}

struct text { char s[200]; size_t n; };

static void put(struct text *t, const char *s)
{
    while (*s && t->n < sizeof t->s - 1) t->s[t->n++] = *s++;
}

static void put_hex(struct text *t, unsigned v, int digits)
{
    char c[2] = {0, 0};
    while (digits--) {
        c[0] = "0123456789abcdef"[(v >> (4 * digits)) & 15];
        put(t, c);
    }
}

static void put_dec(struct text *t, unsigned v)
{
    char c[11];
    int i = sizeof c - 1;
    c[i] = 0;
    do c[--i] = '0' + v % 10; while (v /= 10);
    put(t, c + i);
}

static long screen_ms(void)
{
    struct timespec now = {0, 0};
    raw(SYS_clock_gettime, CLOCK_MONOTONIC, (long)&now, 0, 0, 0);
    return now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

/* The kernel log reaches every console. Before /dev exists, or if it never
 * does, fall back to the console this process was started with. */
static void screen_line(const char *s, size_t n)
{
    static int log = -1;
    struct text t = {.n = 0};
    put(&t, "<5>");
    for (size_t i = 0; i < n && t.n < sizeof t.s - 2; i++) t.s[t.n++] = s[i];
    t.s[t.n++] = '\n';
    if (log < 0) log = raw(SYS_openat, AT_FDCWD, (long)"/dev/kmsg", O_WRONLY | O_CLOEXEC, 0, 0);
    if (log >= 0) raw(SYS_write, log, (long)t.s, t.n, 0, 0);
    else raw(SYS_write, STDOUT_FILENO, (long)(t.s + 3), t.n - 3, 0, 0);
}

/* Forward complete stage lines. */
static void screen_drain(void)
{
    static char buf[512];
    static size_t have;
    long n;
    while ((n = raw(SYS_read, screen_pipe[0], (long)(buf + have), sizeof buf - have, 0, 0)) > 0) {
        size_t from = 0;
        have += n;
        for (size_t i = 0; i < have; i++)
            if (buf[i] == '\n') {
                screen_line(buf + from, i - from);
                from = i + 1;
            }
        if (!from && have == sizeof buf) from = have; /* oversized, drop it */
        memmove(buf, buf + from, have -= from);
    }
}

struct view {
    struct route_receipt route;
    unsigned char initial[5];
    unsigned se0[5], first, slot;
};

static void screen_state(const struct view *v, int details)
{
    static const char *const stages[] = {"START", "PID1", "UDC_WAIT", "ROUTE", "ADAPTER",
        "CHIP", "BEFORE", "WRITE_REPLY", "FINISHED"};
    static const char *const results[] = {"IN_PROGRESS", "NO_ADAPTER", "NO_ID", "UNKNOWN_ID",
        "SKIP", "NO_CC", "CHANGED", "NO_MAILBOX", "ALREADY_USB", "NOT_OPEN",
        "WRITE_UNCERTAIN", "VERIFIED", "UNPROVED"};
    const struct route_receipt *r = &v->route;
    char udc[32];
    struct text t = {.n = 0};
    long fd = raw(SYS_openat, AT_FDCWD, (long)("/sys/class/udc/" UDC "/state"),
                  O_RDONLY | O_CLOEXEC, 0, 0), n = 0;
    if (fd >= 0) {
        n = raw(SYS_read, fd, (long)udc, sizeof udc - 1, 0, 0);
        raw(SYS_close, fd, 0, 0, 0, 0);
    }
    udc[n > 0 ? n - 1 : 0] = 0;
    put(&t, "Y2Q ");
    for (int i = 0; i < 8; i++) {
        const char c[2] = {Y2Q_BUILD_ID[i], 0};
        put(&t, c);
    }
    put(&t, " t=");
    put_dec(&t, screen_ms() / 1000);
    put(&t, "s ");
    put(&t, r->stage < 9 ? stages[r->stage] : "?");
    put(&t, " ");
    put(&t, r->result < 13 ? results[r->result] : "?");
    put(&t, " udc=");
    put(&t, n > 0 ? udc : "none");
    put(&t, " slot=");
    put_dec(&t, v->slot);
    put(&t, " return ");
    put_dec(&t, RETURN_S + SLOT_S * (v->slot < 34 ? v->slot : 0));
    put(&t, "s");
    screen_line(t.s, t.n);
    if (!details) return;
    t.n = 0;
    put(&t, "Y2Q se0=");
    for (int i = 0; i < 5; i++) {
        if (i) put(&t, ",");
        put_hex(&t, v->se0[i], 8);
    }
    screen_line(t.s, t.n);
    t.n = 0;
    put(&t, "Y2Q bc,cc0,cc1,irq,irq=");
    for (int i = 0; i < 5; i++) put_hex(&t, v->initial[i], 2);
    put(&t, " first=");
    put_hex(&t, v->first, 3);
    put(&t, " before=");
    if (r->have_before) put_hex(&t, r->before, 2); else put(&t, "--");
    put(&t, " tx=");
    put_dec(&t, r->tx);
    put(&t, " after=");
    if (r->have_after) put_hex(&t, r->after, 2); else put(&t, "--");
    screen_line(t.s, t.n);
}

static int screen_thread(void *unused)
{
    static struct view now, last;
    long since = 0, drawn = 0;
    int dirty = 0;

    (void)unused;
    for (;;) {
        struct pollfd in = {screen_pipe[0], POLLIN, 0};
        struct timespec tick = {0, 250000000};
        raw(SYS_ppoll, (long)&in, 1, (long)&tick, 0, 0);
        screen_drain();
        __asm__ volatile("" ::: "memory"); /* the main thread changes these */
        memcpy(&now.route, &sample, sizeof now.route);
        memcpy(now.initial, initial, sizeof now.initial);
        memcpy(now.se0, se0, sizeof now.se0);
        now.first = first_route;
        now.slot = return_slot;
        const long ms = screen_ms();
        if (memcmp(&now, &last, sizeof now)) {
            memcpy(&last, &now, sizeof now);
            since = ms;
            dirty = 1;
            continue;
        }
        /* BEFORE lasts at most 50 ms and comes over 3 s after CHIP. With these
         * delays nothing is drawn inside that write window. */
        if (dirty && ms - since >= QUIET_MS) screen_state(&last, 1);
        else if (ms - drawn >= BEAT_MS && ms - since >= 5 * QUIET_MS) screen_state(&last, 0);
        else continue;
        dirty = 0;
        drawn = ms;
    }
    return 0;
}

/* Before the first stage line. Failure costs only the text. */
static void start_screen(void)
{
    static _Alignas(16) char stack[16384];
    if (pipe2(screen_pipe, O_NONBLOCK | O_CLOEXEC) || dup2(screen_pipe[1], STDERR_FILENO) < 0) {
        close(STDERR_FILENO);
        return;
    }
    clone(screen_thread, stack + sizeof stack, CLONE_VM | CLONE_FS | CLONE_FILES |
          CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM, NULL);
}

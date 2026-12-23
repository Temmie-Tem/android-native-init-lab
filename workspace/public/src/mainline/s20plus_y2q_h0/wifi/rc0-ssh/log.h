// SPDX-License-Identifier: MIT
#include <sys/klog.h>

/* Root-only writer in /run. The SSH account can read but cannot alter it.
 * SYSLOG_ACTION_READ_ALL is a non-consuming snapshot of the newest bytes. */
static void snapshot(void)
{
    static char buf[128 * 1024];
    int n = klogctl(3, buf, sizeof buf);
    if (n <= 0) return;
    int fd = open("/run/kernel.new", O_CREAT | O_WRONLY | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) return;
    int ok = write(fd, buf, n) == n && !fchown(fd, 0, 1000) && !fchmod(fd, 0640);
    if (!close(fd) && ok) (void)!rename("/run/kernel.new", "/run/kernel.log");
}

static void await_result(char *out, int size)
{
    long long cutoff = 505000;
    char last[352] = "";
    strcpy(out, "unavailable");
    while (boot_ms() < cutoff) {
        set_slot();
        supervise();
        int n = read_attr("/sys/kernel/y2q_rc0", out, size);
        if (n < 2 || n >= size || out[n-1] != '\n' || memchr(out, '\n', n-1) ||
            memchr(out, 0, n)) {
            strcpy(out, "unavailable");
            break;
        }
        out[n-1] = 0;
        if (strcmp(last, out)) {
            strcpy(last, out);
            snapshot();
        }
        if (!strncmp(out, "done ", 5)) break;
        if (!strncmp(out, "binding", 7) || !strncmp(out, "training", 8) ||
            !strncmp(out, "linked", 6) || !strncmp(out, "reading", 7)) {
            long long near = boot_ms() + 5000;
            if (near < cutoff) cutoff = near;
        } else if (!strncmp(out, "ready ", 6)) {
            cutoff = 505000;
        }
        usleep(100000);
    }
    snapshot();
}

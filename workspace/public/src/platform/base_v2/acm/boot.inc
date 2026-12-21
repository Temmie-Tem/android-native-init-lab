/* Only fixed BV2 stages and integers. The primary console and fds 0..2
 * stay untouched. No ttyGS open, host input, drain, retry or error exit. */
static void acm_note(const char *stage, int value)
{
    int saved = errno;
    int fd = open("/dev/kmsg", O_WRONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    if (fd >= 0) {
        char line[128];
        int n = snprintf(line, sizeof line, "<6>BV2 pid=%ld %s=%d\n",
                         (long)getpid(), stage, value);
        if (n > 0 && (size_t)n < sizeof line) {
            ssize_t sent = write(fd, line, n);
            (void)sent;
        }
        (void)close(fd);
    }
    errno = saved;
}

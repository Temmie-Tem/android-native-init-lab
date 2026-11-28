// SPDX-License-Identifier: MIT
static void respond_once(int fd, const char *challenge, int64_t deadline)
{
    char status[80], reply[192];
    int ctl = open("/sys/kernel/y2q_link", O_WRONLY | O_CLOEXEC);
    if (ctl < 0 || write(ctl, "start\n", 6) != 6)
        park("LINK_START_FAILED", errno);
    close(ctl);
    ctl = open("/sys/kernel/y2q_link", O_RDONLY | O_CLOEXEC);
    if (ctl < 0)
        park("LINK_REPORT_FAILED", errno);
    ssize_t n = read(ctl, status, sizeof(status));
    close(ctl);
    if (n < 1 || n >= (ssize_t)sizeof(status) || status[n-1] != '\n')
        park("LINK_REPORT_INVALID", 0);
    int len = snprintf(reply, sizeof(reply), "\nY2Q7 R " Y2Q_BUILD_ID " %.32s %.*s", challenge, (int)n, status);
    if (len < 0 || len >= (int)sizeof(reply))
        park("LINK_FRAME_INVALID", 0);
    size_t sent = 0;
    while (sent < (size_t)len && now_ms() < deadline) {
        ssize_t count = write(fd, reply + sent, len - sent);
        if (count > 0)
            sent += count;
        else if (count < 0 && errno != EAGAIN && errno != EINTR)
            park("REPLY_FAILED", errno);
        else
            usleep(10000);
    }
    park(sent == (size_t)len ? "REPLY_COMPLETE" : "REPLY_TIMEOUT", 0);
}

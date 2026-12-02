// SPDX-License-Identifier: MIT
/* Guest PID 1, H0 only. Query the outcome already held on respond_once's stack. */
static _Noreturn void cached_status(int fd, const char *op, const char *status,
                                    int status_len, int64_t deadline)
{
    char prefix[96], line[160], response[192];
    int prefix_len = snprintf(prefix, sizeof(prefix), "Y2Q7 Q " Y2Q_BUILD_ID " %.32s ", op);
    if (prefix_len < 0 || (size_t)prefix_len + 32 >= sizeof(line))
        park("QUERY_PREFIX", 0);
    size_t used = 0;
    int discard = 0;
    while (now_ms() < deadline) {
        char buf[96];
        ssize_t n = read(fd, buf, sizeof(buf));
        if (n <= 0) {
            if (!n || (errno != EAGAIN && errno != EINTR)) {
                close(fd);
                used = 0;
                discard = 0;
                fd = open("/dev/ttyGS0", O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
                if (fd >= 0) {
                    struct termios mode;
                    if (tcgetattr(fd, &mode) < 0)
                        park("QUERY_TERMIOS", errno);
                    cfmakeraw(&mode);
                    if (tcsetattr(fd, TCSANOW, &mode) < 0)
                        park("QUERY_TERMIOS", errno);
                }
            }
            usleep(10000);
            continue;
        }
        for (ssize_t i = 0; i < n; i++) {
            if (buf[i] != '\n') {
                if (used < sizeof(line))
                    line[used++] = buf[i];
                else
                    discard = 1;
                continue;
            }
            int valid = !discard && used == (size_t)prefix_len + 32 &&
                        !memcmp(line, prefix, prefix_len);
            used = 0;
            discard = 0;
            if (!valid)
                continue;
            char *poll_nonce = line + prefix_len;
            if (!memcmp(poll_nonce, op, 32))
                continue;
            for (int j = 0; j < 32; j++)
                if (!((poll_nonce[j] >= 'a' && poll_nonce[j] <= 'f') ||
                      (poll_nonce[j] >= '0' && poll_nonce[j] <= '9')))
                    valid = 0;
            if (!valid)
                continue;
            int len = snprintf(response, sizeof(response), "\nY2Q7 S " Y2Q_BUILD_ID
                               " %.32s %.32s %.*s", op, poll_nonce, status_len, status);
            if (len < 0 || (size_t)len >= sizeof(response))
                park("QUERY_FORMAT", 0);
            size_t sent = 0;
            while (sent < (size_t)len && now_ms() < deadline) {
                ssize_t count = write(fd, response + sent, len - sent);
                if (count > 0)
                    sent += count;
                else if (count < 0 && errno != EAGAIN && errno != EINTR)
                    park("QUERY_WRITE", errno);
                else
                    usleep(10000);
            }
            park(sent == (size_t)len ? "QUERY_COMPLETE" : "QUERY_TIMEOUT", 0);
        }
    }
    park("QUERY_EXPIRED", 0);
}

// SPDX-License-Identifier: MIT
#include <poll.h>
#include <stdint.h>
#include <time.h>

static int64_t now_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0)
        park("CLOCK_FAILED", errno);
    return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static void respond_once(int fd, const char *challenge, int64_t deadline)
{
    char report[48];
    size_t n = live_report(report, sizeof(report));
    if (!n)
        park("NO_RAM_STATUS", 0);

    // live_report supplies three validated hex digits and a final newline.
    char reply[] = "\nY2Q6 R " Y2Q_BUILD_ID " " "00000000000000000000000000000000" " 000\n";
    memcpy(reply + sizeof("\nY2Q6 R " Y2Q_BUILD_ID " ") - 1, challenge, 32);
    memcpy(reply + sizeof(reply) - 5, report + n - 4, 4);
    size_t sent = 0;
    while (sent < sizeof(reply) - 1 && now_ms() < deadline) {
        ssize_t count = write(fd, reply + sent, sizeof(reply) - 1 - sent);
        if (count > 0)
            sent += (size_t)count;
        else if (count < 0 && errno != EAGAIN && errno != EINTR)
            park("REPLY_FAILED", errno);
        else
            usleep(10000);
    }
    park(sent == sizeof(reply) - 1 ? "REPLY_COMPLETE" : "REPLY_TIMEOUT", 0);
}

static void serve_nonce(int fd, const char *ready, size_t ready_length)
{
    static const char prefix[] = "Y2Q6 Q " Y2Q_BUILD_ID " ";
    char request[sizeof(prefix) - 1 + 32 + 1];
    size_t used = 0;
    int overlong = 0;
    int64_t next = now_ms();
    const int64_t end = next + 120000;
    for (;;) {
        int64_t now = now_ms();
        if (now >= end)
            park("REQUEST_TIMEOUT", 0);
        if (now >= next) {
            if (write(fd, ready, ready_length) < 0 && errno != EAGAIN && errno != EINTR)
                park("READY_WRITE_FAILED", errno);
            next = now + 1000;
        }
        struct pollfd item = {.fd = fd, .events = POLLIN};
        int timeout = (int)((next < end ? next : end) - now);
        int status = poll(&item, 1, timeout);
        if (status < 0 && errno != EINTR)
            park("REQUEST_POLL_FAILED", errno);
        if (status <= 0)
            continue;
        if (!(item.revents & POLLIN)) {
            if (used)
                park("REQUEST_DISCONNECTED", 0);
            usleep(25000);
            continue;
        }
        char chunk[128];
        ssize_t count = read(fd, chunk, sizeof(chunk));
        if (count < 0 && (errno == EAGAIN || errno == EINTR))
            continue;
        if (count <= 0)
            park("REQUEST_READ_ENDED", count < 0 ? errno : 0);
        for (ssize_t i = 0; i < count; ++i) {
            if (used < sizeof(request))
                request[used++] = chunk[i];
            else
                overlong = 1;
            if (chunk[i] != '\n')
                continue;
            // Before the host sets its tty raw, it can echo our readiness lines.
            // Only a line in the request namespace can consume the one exchange.
            if (used >= 5 && memcmp(request, "Y2Q6 ", 5) == 0) {
                if (overlong || used != sizeof(request) ||
                    memcmp(request, prefix, sizeof(prefix) - 1))
                    park("REQUEST_INVALID", 0);
                const char *challenge = request + sizeof(prefix) - 1;
                for (size_t j = 0; j < 32; j++)
                    if (!((challenge[j] >= '0' && challenge[j] <= '9') ||
                          (challenge[j] >= 'a' && challenge[j] <= 'f')))
                        park("REQUEST_INVALID", 0);
                respond_once(fd, challenge, end);
            }
            used = 0;
            overlong = 0;
        }
    }
}

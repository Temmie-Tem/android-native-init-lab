/* One worker per RAM boot, started once after the station witness.
 * No DNS, RTC writes or clearing STA_UNSYNC (kernel RTC discipline). */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/random.h>
#include <sys/socket.h>
#include <sys/timex.h>
#include <time.h>
#include <unistd.h>
#include "peer_constants.h"

#define US 1000000LL

static int64_t micros(clockid_t id)
{
    struct timespec ts;
    if (clock_gettime(id, &ts))
        _exit(1);
    return ts.tv_sec * US + ts.tv_nsec / 1000;
}

/* Unfold around the build era, independent of a working RTC. */
static int64_t stamp(const uint32_t *t)
{
    int64_t s = (int64_t)ntohl(t[0]) - 2208988800LL;
    if (s < 1735689600)
        s += 1LL << 32;
    if (s >= 4102444800LL || !(t[0] | t[1]))
        return -1;
    return s * US + ((ntohl(t[1]) * US) >> 32);
}

static int sample(int stepped)
{
    uint32_t q[12] = {htonl(0x23000000)}, r[12];
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0), one = 1;
    struct timeval timeout = {.tv_sec = 1};
    struct sockaddr_in peer = {.sin_family = AF_INET, .sin_port = htons(123)};
    if (fd < 0 || inet_pton(AF_INET, APT_HOST_IP, &peer.sin_addr) != 1 ||
        setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, "wlan0", sizeof("wlan0")) ||
        setsockopt(fd, SOL_SOCKET, SO_DONTROUTE, &one, sizeof(one)) ||
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ||
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) ||
        connect(fd, (struct sockaddr *)&peer, sizeof(peer)) ||
        getrandom(q + 10, 8, GRND_NONBLOCK) != 8)
        goto unavailable;
    int64_t start = micros(CLOCK_BOOTTIME);
    if (send(fd, q, sizeof(q), 0) != sizeof(q) ||
        recv(fd, r, sizeof(r), MSG_TRUNC) != sizeof(r))
        goto unavailable;
    int64_t end = micros(CLOCK_BOOTTIME), wall = micros(CLOCK_REALTIME);
    int64_t receive = stamp(r + 8), transmit = stamp(r + 10);
    unsigned flags = ntohl(r[0]) >> 24, stratum = (ntohl(r[0]) >> 16) & 255;
    if ((flags & 63) != 0x24 || flags >> 6 == 3 || !stratum || stratum > 15 ||
        memcmp(r + 6, q + 10, 8) || receive < 0 || transmit < receive ||
        end - start > US || transmit - receive > end - start)
        goto unavailable;
    int64_t utc = transmit + (end - start - (transmit - receive)) / 2;
    if (!stepped) {
        struct timespec ts = {.tv_sec = utc / US, .tv_nsec = utc % US * 1000};
        if (clock_settime(CLOCK_REALTIME, &ts))
            goto unavailable;
    } else {
        struct timex tx = {.modes = ADJ_OFFSET_SINGLESHOT, .offset = utc - wall};
        if (adjtimex(&tx) < 0)
            goto unavailable;
    }
    close(fd);
    fprintf(stderr, "L1 NTP %s_us=%lld utc_us=%lld boot_us=%lld\n",
            stepped ? "slew" : "step", (long long)(utc - wall),
            (long long)utc, (long long)end);
    return 1;
unavailable:
    if (fd >= 0)
        close(fd);
    fprintf(stderr, "L1 NTP unavailable\n");
    return 0;
}

int main(void)
{
    int stepped = 0;
    struct timespec due;
    if (clock_gettime(CLOCK_BOOTTIME, &due))
        return 1;
    for (int i = 0; i < 5; ++i) {
        if (i && clock_nanosleep(CLOCK_BOOTTIME, TIMER_ABSTIME, &due, NULL))
            return 1;
        if (sample(stepped))
            stepped = 1;
        due.tv_sec += 60;
    }
    return stepped ? 0 : 2;
}

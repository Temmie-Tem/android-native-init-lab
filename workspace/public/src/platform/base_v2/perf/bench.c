// SPDX-License-Identifier: MIT
// One finite, unprivileged measurement. No discovery, DNS or file I/O.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/tcp.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static void fail(const char *s)
{
    fprintf(stderr, "bench: %s\n", s);
    exit(1);
}

static int checked(int rc, const char *op)
{
    if (rc < 0) {
        perror(op);
        exit(1);
    }
    return rc;
}

static unsigned number(const char *arg, unsigned min, unsigned max)
{
    char *end;
    errno = 0;
    unsigned long n = strtoul(arg, &end, 10);
    if (errno || *end || end == arg || n < min || n > max)
        fail("invalid number");
    return n;
}

static double now(clockid_t clock)
{
    struct timespec t;
    checked(clock_gettime(clock, &t), "clock");
    return t.tv_sec + t.tv_nsec * 1e-9;
}

static void rate(const char *phase, size_t n, double seconds, double cpu)
{
    if (seconds <= 0)
        fail("invalid interval");
    printf("%s bytes=%zu seconds=%.6f MB/s=%.3f cpu_seconds=%.6f cpu_end=%d\n",
           phase, n, seconds, n / seconds / 1e6, cpu, sched_getcpu());
}

static void memory(size_t n)
{
    unsigned char *a = malloc(n), *b = malloc(n);
    if (!a || !b)
        fail("allocation failed");
    // Dirty both mappings first. The compiler must keep all four passes.
    memset(a, 1, n);
    memset(b, 2, n);
    __asm__ volatile ("" : : "r"(a), "r"(b) : "memory");
    for (int i = 0; i < 2; ++i) {
        int pattern = i ? 0 : 0x5a;
        double cpu = now(CLOCK_PROCESS_CPUTIME_ID), t = now(CLOCK_MONOTONIC);
        memset(a, pattern, n);
        __asm__ volatile ("" : : "r"(a) : "memory");
        double dt = now(CLOCK_MONOTONIC) - t;
        rate(i ? "zero" : "fill", n, dt, now(CLOCK_PROCESS_CPUTIME_ID) - cpu);
        cpu = now(CLOCK_PROCESS_CPUTIME_ID);
        t = now(CLOCK_MONOTONIC);
        memcpy(b, a, n);
        __asm__ volatile ("" : : "r"(b) : "memory");
        dt = now(CLOCK_MONOTONIC) - t;
        rate("copy", n, dt, now(CLOCK_PROCESS_CPUTIME_ID) - cpu);
        cpu = now(CLOCK_PROCESS_CPUTIME_ID);
        t = now(CLOCK_MONOTONIC);
        unsigned diff = 0;
        for (size_t j = 0; j < n; ++j)
            diff |= b[j] ^ pattern;
        dt = now(CLOCK_MONOTONIC) - t;
        if (diff)
            fail("copy verification failed");
        rate("read-verify", n, dt, now(CLOCK_PROCESS_CPUTIME_ID) - cpu);
    }
    free(a);
    free(b);
}

static struct sockaddr_in endpoint(const char *var, unsigned port)
{
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(port)};
    const char *value = getenv(var);
    if (!value || inet_pton(AF_INET, value, &a.sin_addr) != 1 ||
        !a.sin_addr.s_addr || (ntohl(a.sin_addr.s_addr) >> 24) >= 224)
        fail("set BENCH_LOCAL and BENCH_PEER to numeric unicast IPv4 endpoints");
    return a;
}

static void transfer(int fd, int tx, void *buf, size_t len)
{
    unsigned char *p = buf;
    while (len) {
        ssize_t done = tx ? send(fd, p, len, MSG_NOSIGNAL) : recv(fd, p, len, 0);
        if (done <= 0)
            fail("incomplete transfer");
        len -= done;
        p += done;
    }
}

static void tcp(int server, int tx, size_t n, unsigned port)
{
    struct sockaddr_in local = endpoint("BENCH_LOCAL", server ? port : 0);
    struct sockaddr_in peer = endpoint("BENCH_PEER", server ? 0 : port);
    int fd = checked(socket(AF_INET, SOCK_STREAM, 0), "socket");
    if (server) {
        int on = 1;
        checked(setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on)), "reuse");
    }
    checked(bind(fd, (struct sockaddr *)&local, sizeof(local)), "bind");
    if (server) {
        checked(listen(fd, 1), "listen");
        puts("ready");
        fflush(stdout);
        struct sockaddr_in from;
        socklen_t len = sizeof(from);
        int connected = checked(accept(fd, (struct sockaddr *)&from, &len), "accept");
        close(fd);
        if (from.sin_addr.s_addr != peer.sin_addr.s_addr)
            fail("unexpected peer");
        fd = connected;
    } else {
        checked(connect(fd, (struct sockaddr *)&peer, sizeof(peer)), "connect");
    }

    // Both sides choose the direction and exact byte count independently.
    uint32_t hello[2] = {htonl(n), htonl(tx)}, remote[2];
    transfer(fd, 1, hello, sizeof(hello));
    transfer(fd, 0, remote, sizeof(remote));
    if (hello[0] != remote[0] || ntohl(remote[1]) != (unsigned)!tx)
        fail("direction or length mismatch");

    unsigned char buf[65536];
    memset(buf, 0xa5, sizeof(buf));
    double cpu = now(CLOCK_PROCESS_CPUTIME_ID), start = now(CLOCK_MONOTONIC);
    for (size_t left = n; left; left -= sizeof(buf))
        transfer(fd, tx, buf, sizeof(buf));
    // Include a final receiver acknowledgement in the sender's interval.
    unsigned char ack = 1;
    if (tx) {
        checked(shutdown(fd, SHUT_WR), "shutdown");
        transfer(fd, 0, &ack, 1);
        if (ack != 1)
            fail("missing acknowledgement");
    }
    double dt = now(CLOCK_MONOTONIC) - start;
    cpu = now(CLOCK_PROCESS_CPUTIME_ID) - cpu;
    if (!tx) {
        if (recv(fd, buf, 1, 0) != 0)
            fail("unexpected stream tail");
        transfer(fd, 1, &ack, 1);
    }
    struct tcp_info info = {0};
    socklen_t size = sizeof(info);
    checked(getsockopt(fd, IPPROTO_TCP, TCP_INFO, &info, &size), "TCP_INFO");
    close(fd);
    rate(tx ? "send-acked" : "receive", n, dt, cpu);
    if (tx)
        printf("rtt_us=%u retrans=%u cwnd_segments=%u mss=%u\n",
               info.tcpi_rtt, info.tcpi_total_retrans, info.tcpi_snd_cwnd, info.tcpi_snd_mss);
}

int main(int argc, char **argv)
{
    alarm(30);
    int mem = argc >= 2 && !strcmp(argv[1], "mem");
    if ((mem && argc != 4) || (!mem && argc != 6))
        fail("mem CPU|- MiB  OR  listen|connect tx|rx CPU|- MiB port");
    char **args = argv + (mem ? 2 : 3);
    if (strcmp(args[0], "-")) {
        unsigned cpu = number(args[0], 0, CPU_SETSIZE - 1);
        cpu_set_t set;
        CPU_ZERO(&set);
        CPU_SET(cpu, &set);
        checked(sched_setaffinity(0, sizeof(set), &set), "affinity");
    }
    size_t n = (size_t)number(args[1], 1, 512) << 20;
    if (mem) {
        memory(n);
    } else {
        int server = !strcmp(argv[1], "listen"), tx = !strcmp(argv[2], "tx");
        if ((!server && strcmp(argv[1], "connect")) || (!tx && strcmp(argv[2], "rx")))
            fail("invalid mode");
        tcp(server, tx, n, number(args[2], 1024, 65535));
    }
    return 0;
}

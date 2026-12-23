// SPDX-License-Identifier: MIT
/* Manual, one process at a time per invocation. All measurements are wall time. */
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define SIZE (8U << 20)
static uint64_t ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) exit(1);
    return now.tv_sec * 1000000000ULL + now.tv_nsec;
}

static int cpus(void)
{
    cpu_set_t original, one;
    if (sched_getaffinity(0, sizeof original, &original)) return 1;
    for (int i = 0; i < CPU_SETSIZE; ++i) {
        if (!CPU_ISSET(i, &original)) continue;
        CPU_ZERO(&one);
        CPU_SET(i, &one);
        if (sched_setaffinity(0, sizeof one, &one)) return 1;
        uint64_t start = ns(), stop, n = 0, x = start;
        do {
            for (unsigned k = 0; k < 65536; k++) {
                x ^= x >> 12;
                x ^= x << 25;
                x ^= x >> 27;
            }
            n += 65536;
            stop = ns();
        } while (stop - start < 100000000);
        if (!x || sched_getcpu() != i) return 1;
        printf("cpu=%d xorshift_Miter_s=%.1f\n", i, n * 1000.0 / (stop - start));
    }
    return sched_setaffinity(0, sizeof original, &original);
}

/* Use the image's static SHA-256 applet. Include pipe and startup costs.
 * Compare the result privately against SHA-256 of exactly 16 MiB of zeros. */
static int hash_speed(void *a)
{
    int in[2], out[2], status;
    char result[128];
    memset(a, 0, SIZE);
    if (pipe(in) || pipe(out)) return 1;
    uint64_t start = ns();
    pid_t child = fork();
    if (child < 0) return 1;
    if (!child) {
        if (dup2(in[0], 0) < 0 || dup2(out[1], 1) < 0) _exit(1);
        close(in[0]); close(in[1]); close(out[0]); close(out[1]);
        execl("/bin/busybox", "busybox", "sha256sum", (char *)NULL);
        _exit(1);
    }
    close(in[0]); close(out[1]);
    for (unsigned i = 0; i < 2; i++) {
        size_t pos = 0;
        while (pos < SIZE) {
            ssize_t n = write(in[1], (char *)a + pos, SIZE - pos);
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) return 1;
            pos += n;
        }
    }
    close(in[1]);
    ssize_t n = read(out[0], result, sizeof result);
    close(out[0]);
    if (waitpid(child, &status, 0) != child || status || n < 64 ||
        memcmp(result, "080acf35a507ac9849cfcba47dc2ad83e01b75663a516279c8b9d243b719643e", 64)) return 1;
    printf("sha256_pipe_MiB_s=%.1f verify=ok\n", 16e9 / (ns() - start));
    return 0;
}

int main(void)
{
    alarm(15);
    if (cpus()) return 1;
    uint32_t *a = malloc(SIZE), *b = malloc(SIZE);
    if (!a || !b) return 1;
    for (unsigned i = 0; i < SIZE / 4; ++i) a[i] = i * 2654435761U;
    uint64_t start = ns();
    for (unsigned k = 0; k < 8; ++k) {
        memcpy(b, a, SIZE);
        __asm__ volatile("" : : "r"(b) : "memory");
    }
    uint64_t elapsed = ns() - start;
    for (unsigned i = 0; i < SIZE / 4; ++i)
        if (b[i] != i * 2654435761U) return 1;
    printf("copy_MiB_s=%.1f verified_bytes=%u\n", 64e9 / elapsed, SIZE);
    return hash_speed(a);
}

// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <errno.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

struct line {
    struct line *next;
    uint64_t pad[7];
};
_Static_assert(sizeof(struct line) == 64, "one cache line");

static uint64_t ns(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &t)) exit(2);
    return 1000000000ULL*t.tv_sec + t.tv_nsec;
}

static void measure(int cpu, struct line *data, unsigned kib)
{
    const unsigned lines = kib * 16;
    unsigned seed = 0x8250, steps = lines < 65536 ? 65536 : lines;
    unsigned rounds = kib < 8192 ? 8192 / kib : 1;
    uint64_t sum = 0, begin, end, read_ns;
    struct line *p = data;

    /* Insert each new line after a pseudo-random predecessor. The result
     * is one cycle over every line, including for the largest working set. */
    p->next = p;
    for (unsigned i = 1; i < lines; ++i) {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        unsigned j = seed % i;
        data[i].next = data[j].next;
        data[j].next = &data[i];
    }
    for (unsigned i = 0; i < lines; ++i) p = p->next;
    if (p != data) exit(3);
    begin = ns();
    for (unsigned i = 0; i < steps; ++i) p = p->next;
    __asm__ volatile("" : "+r"(p) : : "memory");
    end = ns();
    if (p != data || end <= begin) exit(3);
    memset(data, 1, kib * 1024UL);
    uint64_t *v = (void *)data;
    uint64_t t = ns();
    for (unsigned pass = 0; pass < rounds; ++pass) {
        __asm__ volatile("" : : "r"(v) : "memory");
        for (unsigned i = 0; i < kib * 128; ++i) sum += v[i];
    }
    __asm__ volatile("" : "+r"(sum) : : "memory");
    read_ns = ns() - t;
    if (!read_ns || sum != 0x0101010101010101ULL * kib * 128 * rounds || sched_getcpu() != cpu)
        exit(3);
    printf("cpu=%d KiB=%u latency_ns=%.2f stream_MiB_s=%.2f verify=ok\n", cpu, kib,
           (end-begin)/(double)steps, (double)kib * rounds * 1e9 / (1024 * read_ns));
    fflush(stdout);
}

static int number(const char *s, int max)
{
    char *end;
    errno = 0;
    long x = strtol(s, &end, 10);
    if (*end || end == s || x < 0 || x > max || errno) exit(2);
    return (int)x;
}

int main(int argc, char **argv)
{
    int selected = argc > 1 ? number(argv[1], 7) : -1;
    int mib = argc > 2 ? number(argv[2], 64) : 64;
    cpu_set_t orig, one;
    struct line *data;
    if (argc > 3 || !mib || (mib & (mib-1)) || sched_getaffinity(0, sizeof(orig), &orig))
        return 2;
    if (selected >= 0 && !CPU_ISSET(selected, &orig)) return 2;
    data = aligned_alloc(64, (size_t)mib << 20);
    if (!data) return 1;
    memset(data, 0, (size_t)mib << 20);
    for (int cpu = 0; cpu < 8; ++cpu) {
        if (!CPU_ISSET(cpu, &orig) || (selected >= 0 && selected != cpu)) continue;
        CPU_ZERO(&one);
        CPU_SET(cpu, &one);
        if (sched_setaffinity(0, sizeof(one), &one)) return 1;
        for (unsigned kib = 4; kib <= (unsigned)mib * 1024; kib *= 2)
            measure(cpu, data, kib);
    }
    free(data);
    return sched_setaffinity(0, sizeof(orig), &orig) != 0;
}

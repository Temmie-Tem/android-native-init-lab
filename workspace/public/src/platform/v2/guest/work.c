/* Two bounded workloads on anonymous RAM. One unit is a complete block. */
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "lab.h"

static uint64_t mix(uint64_t x)
{
    for (int i = 0; i < 16384; ++i) {
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        x *= UINT64_C(2685821657736338717);
    }
    return x;
}

void work(struct progress *p, unsigned kind, unsigned active, uint64_t start)
{
    static unsigned char a[65536], b[65536];
    memset(a, 7, sizeof a);
    uint64_t x = 1, n = 0;
    for (;;) {
        uint64_t t = ms() - start;
        if (t % 100 >= active) {
            usleep(1000);
            continue;
        }
        if (kind == 1) {
            x = mix(x);
        } else {
            a[n % sizeof a] = (unsigned char)x;
            memcpy(b, a, sizeof a);
            __asm__ volatile("" : : "r"(b) : "memory");
            x = b[(n + 1) % sizeof b] + 1;
        }
        p->checksum = x;
        atomic_store(&p->units, ++n);
    }
}

#pragma once
#include <stdatomic.h>
#include <stdint.h>
struct progress {
    _Atomic uint64_t units;
    volatile uint64_t checksum;
};
uint64_t ms(void);
void work(struct progress *, unsigned, unsigned, uint64_t);

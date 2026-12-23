/* Pre-fault two buffers, stream on one CPU per policy and verify outside
 * the timed interval. Count useful copy bytes, not twice the payload. */
static int streams(void)
{
    const size_t bytes = 20u << 20, words = bytes / sizeof(uint64_t);
    const int cpus[] = {0, 4, 7};
    uint64_t *a = malloc(bytes), *b = malloc(bytes);
    cpu_set_t old, one;
    int tested = 0;
    if (!a || !b || sched_getaffinity(0, sizeof old, &old)) return 1;
    for (size_t i = 0; i < words; i++) {
        a[i] = i + 1;
        b[i] = ~i;
    }
    for (unsigned j = 0; j < 3; j++) {
        int cpu = cpus[j];
        uint64_t sum = 0;
        if (!CPU_ISSET(cpu, &old)) continue;
        CPU_ZERO(&one);
        CPU_SET(cpu, &one);
        if (sched_setaffinity(0, sizeof one, &one)) return 1;
        uint64_t start = ns();
        for (unsigned pass = 0; pass < 3; pass++) {
            for (size_t i = 0; i < words; i++) a[i] = i + pass;
            __asm__ volatile("" : : "r"(a) : "memory");
        }
        uint64_t written = ns();
        for (unsigned pass = 0; pass < 3; pass++) {
            __asm__ volatile("" : : "r"(a) : "memory");
            for (size_t i = 0; i < words; i++) sum += a[i];
        }
        uint64_t read_end = ns();
        for (unsigned pass = 0; pass < 3; pass++) {
            memcpy(b, a, bytes);
            __asm__ volatile("" : : "r"(b) : "memory");
        }
        uint64_t end = ns();
        if (sum != 3 * words * (words + 3) / 2 || sched_getcpu() != cpu) return 1;
        for (size_t i = 0; i < words; i++) if (b[i] != i + 2) return 1;
        printf("cluster_cpu=%d read_MiB_s=%.1f write_MiB_s=%.1f copy_MiB_s=%.1f verify=ok\n",
               cpu, 60e9 / (read_end - written), 60e9 / (written - start), 60e9 / (end - read_end));
        tested++;
    }
    free(b);
    free(a);
    return !tested || sched_setaffinity(0, sizeof old, &old);
}

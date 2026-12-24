// SPDX-License-Identifier: GPL-2.0-only
/* Limit new work by elapsed time. Drain the already issued reads, each
 * still subject to the transport deadline. Keep partial results on failure. */
static uint64_t deadline_ns;
static atomic_uint finished;
#ifdef U7_VM
static int model_slow;
#endif
static void *reader(void *arg)
{
    while (!atomic_load(&failed) && now_ns() < deadline_ns) {
        unsigned i = atomic_fetch_add(&next,1);
        if (i >= CHUNKS) break;
#ifdef U7_VM
        if (model_slow) usleep(200000);
#endif
        if (pread(disk,buffers[(uintptr_t)arg],CHUNK,(off_t)i*CHUNK) != CHUNK) {
            atomic_store(&failed,1);
            break;
        }
        uint64_t end = now_ns(), prev = atomic_load(&last_read);
        while (end > prev && !atomic_compare_exchange_weak(&last_read,&prev,end)) {}
        atomic_fetch_add(&completed,1);
    }
    atomic_fetch_add(&finished,1);
    return NULL;
}

static int benchmark(unsigned depth)
{
    pthread_t jobs[4];
    uint64_t bytes, start = now_ns(), end, us;
    struct counters before = {}, after = {};
    int initial = -1, temp = -1, peak = -1, samples = 0, rc = 0;
    unsigned made = 0;
    double busy = -1;
#ifdef U7_VM
    char line[1024];
    FILE *f = fopen("/proc/cmdline","r");
    if (f) {
        model_slow = fgets(line,sizeof(line),f) && strstr(line,"testcase=slow-qd");
        fclose(f);
    }
#endif
    disk = ro("sda",&bytes);
    if (disk < 0 || bytes != 62458880ULL*4096 || sample(&before,&initial)) {
        rc = 8;
        goto result;
    }
    peak = initial;
    start = now_ns();
    deadline_ns = start + 5000000000ULL;
    for (; made<depth; made++) {
        if (pthread_create(jobs+made,NULL,reader,(void *)(uintptr_t)made)) {
            atomic_store(&failed,1);
            rc = 9;
            break;
        }
    }
    do {
        if (sample(&after,&temp)) {
            atomic_store(&failed,1);
            rc = 10;
            break;
        }
        if (temp > peak) peak = temp;
        samples++;
        usleep(10000);
    } while (atomic_load(&finished) < made);
    for (unsigned i=0;i<made;i++) pthread_join(jobs[i],NULL);
    if (!rc && (atomic_load(&failed) || !atomic_load(&completed))) rc = 11;
    if (sample(&after,&temp)) {
        if (!rc) rc = 10;
    } else {
        if (temp > peak) peak = temp;
        if (after.total > before.total && after.busy >= before.busy)
            busy = 100.0*(after.busy-before.busy)/(after.total-before.total);
    }
result:
    end = rc ? now_ns() : atomic_load(&last_read);
    us = end > start ? (end-start)/1000 : 0;
    bytes = (uint64_t)atomic_load(&completed)*CHUNK;
    fprintf(out,"bench=qd%u bytes=%lu elapsed_us=%lu seconds=%.6f MiB_s=%.3f cpu_pct=%.1f start_mC=%d peak_mC=%d end_mC=%d samples=%d stop=%s rc=%d\n",
            depth,bytes,us,us/1000000.0,us ? bytes*1000000.0/(1048576.0*us) : 0.0,
            busy,initial,peak,temp,samples,rc ? "error" : bytes==CHUNK*CHUNKS ? "bytes" : "time",rc);
    if (disk >= 0) close(disk);
    return rc;
}

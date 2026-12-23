/* Separate, opt-in diagnostic. No changes to BV21 rows, pull cursors or credit. */
#define SLAB_MAX (128*1024)
static struct {
    char kind[4], boot[36];
    uint32_t seq, boot_ms, elapsed_ms, slab_kib, read_us, length;
    unsigned char body[SLAB_MAX+1];
} record;
_Static_assert(offsetof(typeof(record), body) == 64, "diagnostic header");
static int output;

static int send_ok(int fd, const void *buf, size_t n)
{
    const char *p = buf;
    while (n) {
        ssize_t k = write(fd, p, n);
        if (k <= 0) return 0;
        n -= k;
        p += k;
    }
    return 1;
}

static void send_all(int fd, const void *buf, size_t n)
{
    assert(send_ok(fd, buf, n));
}

static int emit(const char kind[4], unsigned length)
{
    unsigned char mac[32];
    assert(length && length <= SLAB_MAX);
    memcpy(record.kind, kind, 4);
    record.length = length;
    apt_mac(&record, 64+length, mac);
    return send_ok(output, &record, 64+length) && send_ok(output, mac, sizeof mac);
}

static uint64_t usec(void)
{
    struct timespec t;
    assert(!clock_gettime(CLOCK_BOOTTIME, &t));
    return t.tv_sec*1000000ULL + t.tv_nsec/1000;
}

/* Called on a copy of a published row in the diagnostic worker only.
 * Never read slabinfo in the health or watchdog loop. */
static void slab_sample(const struct sample *row)
{
    if ((row->seq-1)%120) return;
    assert(row->seq && row->seq <= 8641 && row->slab_kib);
    record.seq = row->seq;
    record.boot_ms = row->boot_ms;
    record.elapsed_ms = row->elapsed_ms;
    record.slab_kib = row->slab_kib;
    uint64_t start = usec();
    FILE *f = fopen("/proc/slabinfo", "r");
    assert(f);
    size_t n = fread(record.body, 1, sizeof record.body, f);
    assert(feof(f) && !ferror(f) && n && n <= SLAB_MAX && record.body[n-1] == '\n');
    fclose(f);
    record.read_us = usec()-start;
    assert(emit("SL72", n));
}

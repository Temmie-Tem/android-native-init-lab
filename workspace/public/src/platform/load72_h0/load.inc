/* H0 only. One bound PC, no DNS, routing, file I/O or general HTTP server.
 * Burst format and exact RAM verification from wifi-load 73046c882d. */
#define MIB (1 << 20)
#define STALL 5000
#define CAP 100000
#define LOAD_PORT 18080
enum direction { NONE, TX, RX };
enum reason { COMPLETE, ZONE, BATTERY, STALE, GAP, WORKER, RATE };
enum fault { NORMAL, HOT_ZONE, HOT_CELL, OLD, PARTIAL };
static const char get[] = "GET /burst HTTP/1.0\r\n\r\n";
static const char put[] = "PUT /burst HTTP/1.0\r\nContent-Length: 1048576\r\n\r\n";
static const char ok[] = "HTTP/1.0 200 OK\r\nContent-Length: 1048576\r\n\r\n";
static const char done[] = "HTTP/1.0 204 No Content\r\n\r\n";
static char body[MIB], incoming[MIB];
static struct progress {
    _Atomic unsigned last, worst, attempts, whole, finished, cpu_ms[2], blocks[2];
} *progress;

static struct sockaddr_in endpoint(const char *ip, unsigned port)
{
    return (struct sockaddr_in){.sin_family=AF_INET, .sin_port=htons(port),
                                .sin_addr.s_addr=inet_addr(ip)};
}

static int bound(const char *dev, const char *ip, unsigned port)
{
    int s = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    struct sockaddr_in local = endpoint(ip, port);
    assert(s >= 0 && !setsockopt(s, SOL_SOCKET, SO_BINDTODEVICE, dev, strlen(dev)+1));
    assert(!setsockopt(s, SOL_SOCKET, SO_DONTROUTE, &one, sizeof one));
    assert(!setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one));
    assert(!bind(s, (void *)&local, sizeof local));
    return s;
}

static void expect(int fd, const char *p, size_t n)
{
    assert(n <= MIB && recv(fd, incoming, n, MSG_WAITALL) == n && !memcmp(incoming, p, n));
}

static void serve(int listener, int dir, int fault)
{
    for (unsigned i=0; i<CAP; i++) {
        struct sockaddr_in peer;
        socklen_t len = sizeof peer;
        int fd = accept(listener, (void *)&peer, &len);
        assert(fd >= 0 && peer.sin_family == AF_INET && peer.sin_addr.s_addr == inet_addr(PC));
        if (dir == TX) {
            expect(fd, get, sizeof get-1);
            send_all(fd, ok, sizeof ok-1);
            if (fault == PARTIAL && i == 4) {
                send_all(fd, body, 32768);
                pause();
            }
            send_all(fd, body, MIB);
        } else {
            expect(fd, put, sizeof put-1);
            expect(fd, body, MIB);
            send_all(fd, done, sizeof done-1);
        }
        close(fd);
    }
    pause();
}

static void client(int ns, int dir, unsigned end)
{
    assert(!setns(ns, CLONE_NEWNET));
    close(ns);
    struct sockaddr_in dst = endpoint(PHONE, LOAD_PORT);
    while (clock_ms() < end) {
        if (progress->attempts >= CAP) _exit(2);
        progress->attempts++;
        int fd = bound("eth1", PC, 0);
        assert(!connect(fd, (void *)&dst, sizeof dst));
        if (dir == TX) {
            send_all(fd, get, sizeof get-1);
            expect(fd, ok, sizeof ok-1);
            expect(fd, body, MIB);
        } else {
            send_all(fd, put, sizeof put-1);
            send_all(fd, body, MIB);
            expect(fd, done, sizeof done-1);
        }
        char c;
        assert(read(fd, &c, 1) == 0);
        close(fd);
        unsigned now = clock_ms(), gap = now-progress->last;
        if (gap > progress->worst) progress->worst = gap;
        progress->last = now;
        if (now <= end) progress->whole++;
        if (gap >= STALL) break;
    }
    progress->finished = 1;
    pause();
}

static void burn(unsigned i)
{
    assert(nice(5) >= 0);
    volatile uint32_t x = i+1;
    for (;;) {
        for (unsigned j=0; j<65536; j++) x = x*1664525U+1013904223U;
        struct timespec t;
        assert(!clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t));
        progress->cpu_ms[i] = t.tv_sec*1000 + t.tv_nsec/1000000;
        progress->blocks[i]++;
    }
}

static int limit(const struct sample *s, unsigned now, unsigned zone_ms)
{
    if (s->reason || !s->gauge_ms || !zone_ms || now-zone_ms >= 750 ||
        now-s->gauge_ms >= 35000 || s->battery_mc < 0) return STALE;
    if (s->battery_mc >= 42000) return BATTERY;
    for (unsigned i=0; i<ZONES; i++) {
        if (s->zones_mc[i] < 1000) return STALE;
        if (s->zones_mc[i] >= 65000) return ZONE;
    }
    return COMPLETE;
}

static pid_t worker(void)
{
    pid_t parent = getpid(), pid = fork();
    assert(pid >= 0);
    if (!pid) {
        assert(!prctl(PR_SET_PDEATHSIG, SIGKILL) && getppid() == parent);
        close(output);
    }
    return pid;
}

/* Parent alone samples and stops. A blocked accept, send or receive cannot
 * defer a trip. Stop and reap before emitting the signed phase result. */
static int phase(int ns, unsigned dir, unsigned cpus, unsigned ms, int fault)
{
    assert(dir <= RX && cpus <= 2 && (dir || cpus) && ms && ms <= 300000);
    memset(progress, 0, sizeof *progress);
    struct sample s = {0};
    unsigned start = clock_ms(), end = start+ms, last = start;
    unsigned blocks[2] = {0}, changed[2] = {start, start}, longest = 0;
    progress->last = start;
    int reason = sensors(&s, start, 0, fault);
    pid_t jobs[4];
    unsigned n = 0;
    if (!reason && dir) {
        int sock = bound("wlan0", PHONE, LOAD_PORT);
        assert(!listen(sock, 1));
        if (!(jobs[n++] = worker())) { serve(sock, dir, fault); _exit(1); }
        close(sock);
        if (!(jobs[n++] = worker())) { client(ns, dir, end); _exit(1); }
    }
    for (unsigned i=0; !reason && i<cpus; i++)
        if (!(jobs[n++] = worker())) { burn(i); _exit(1); }

    while (!reason) {
        unsigned now = clock_ms();
        reason = sensors(&s, now, now-start, fault);
        if (now-last >= 750) reason = STALE;
        last = now;
        if (reason) break;
        for (unsigned i=0; i<cpus; i++) {
            unsigned seen = progress->blocks[i], delay = now-changed[i];
            if (delay > longest) longest = delay;
            if (delay >= 1000) reason = WORKER;
            if (seen != blocks[i]) { changed[i] = now; blocks[i] = seen; }
        }
        for (unsigned i=0; i<n; i++) {
            siginfo_t status = {0};
            assert(!waitid(P_PID, jobs[i], &status, WEXITED | WNOHANG | WNOWAIT));
            if (status.si_pid) reason = WORKER;
        }
        if (reason) break;
        unsigned newest = progress->last;
        if (dir && (progress->worst >= STALL || (now >= newest && now-newest >= STALL))) {
            reason = GAP;
            break;
        }
        if (now >= end && (!dir || progress->finished)) {
            if (dir && progress->whole*8ULL*MIB < 5000ULL*ms) reason = RATE;
            for (unsigned i=0; i<cpus; i++)
                if (!progress->blocks[i] || !progress->cpu_ms[i]) reason = WORKER;
            break;
        }
        usleep(50000);
    }
    for (unsigned i=0; i<n; i++) assert(!kill(jobs[i], SIGKILL));
    for (unsigned i=0; i<n; i++) assert(waitpid(jobs[i], NULL, 0) == jobs[i]);
    record.seq++;
    record.boot_ms = clock_ms();
    record.elapsed_ms = record.boot_ms-start;
    uint32_t result[] = {dir, cpus, ms, reason, s.cpu_mc, s.battery_mc, progress->attempts,
        progress->whole, progress->worst, progress->blocks[0], progress->blocks[1],
        progress->cpu_ms[0], progress->cpu_ms[1], dir ? record.boot_ms-progress->last : 0,
        longest, s.gauge_ms};
    memcpy(record.body, result, sizeof result);
    emit("LD72", sizeof result);
    return reason;
}

/* VM-only PROTOTYPE of the bounded RAM logger proposed in the resident design
 * (section 2, "Logs": fixed ring of at most 32,768 payload bytes, dropped records
 * counted in fixed storage, producers never create log files or block). It is not
 * a product logger and there is no such logger in the installed tree.
 *
 * In log-full the log tmpfs is filled to ENOSPC (bytes; inodes stay free). The
 * producer drops counted there come from a deliberately stalled logger pipe in the
 * disconnect phase, not from tmpfs exhaustion.
 *
 * Two in-guest virtio-net link pairs on separate QEMU hubs stand in for USB (NCM)
 * and LAN; both ends are inside the guest (the peer in its own netns). Address
 * changes on the LAN link model lease loss/renewal; they are not DHCP. */
#include <arpa/inet.h>
#include <linux/rtnetlink.h>
#include <net/if.h>
#include <sched.h>

#define RECORD_SIZE 1024
#define CYCLE_RECORDS 128
#define LOG_PORT 2222
#define RING LOGS "/ring"
#define COUNTERS LOGS "/counts"
#define PRESSURE LOGS "/pressure"
static const unsigned capacities[] = {8, 16, 32}; /* records; 32 x 1 KiB = 32,768 bytes maximum */

struct ring_count { unsigned written, overwritten, producer_dropped, spill_refused; };

static int transfer_exact(int fd, void *data, size_t size, int send)
{
    size_t done = 0;
    while (done < size) {
        ssize_t n = send ? write(fd, (char *)data+done, size-done) : read(fd, (char *)data+done, size-done);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return -1;
        done += n;
    }
    return 0;
}

static void interface(const char *name, const char *address)
{
    struct ifreq request = {0};
    struct sockaddr_in *addr = (void *)&request.ifr_addr;
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    require(fd >= 0, "address-socket");
    snprintf(request.ifr_name, sizeof(request.ifr_name), "%s", name);
    addr->sin_family = AF_INET;
    require(inet_pton(AF_INET, address, &addr->sin_addr) == 1 &&
            !ioctl(fd, SIOCSIFADDR, &request), "lease-address");
    addr->sin_addr.s_addr = htonl(0xffffff00);
    require(!ioctl(fd, SIOCSIFNETMASK, &request) && !ioctl(fd, SIOCGIFFLAGS, &request), "lease-prefix");
    request.ifr_flags |= IFF_UP;
    require(!ioctl(fd, SIOCSIFFLAGS, &request) && !close(fd), "lease-link");
}

static void move_link(const char *name, pid_t pid)
{
    struct {
        struct nlmsghdr head;
        struct ifinfomsg link;
        struct rtattr attr;
        int pid;
    } change = {
        .head = {.nlmsg_len = sizeof(change), .nlmsg_type = RTM_NEWLINK,
                 .nlmsg_flags = NLM_F_REQUEST | NLM_F_ACK, .nlmsg_seq = 1},
        .link = {.ifi_family = AF_UNSPEC, .ifi_index = if_nametoindex(name)},
        .attr = {.rta_type = IFLA_NET_NS_PID, .rta_len = RTA_LENGTH(sizeof(int))},
        .pid = pid,
    };
    struct sockaddr_nl kernel = {.nl_family = AF_NETLINK};
    int fd = socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC, NETLINK_ROUTE);
    require(fd >= 0 && change.link.ifi_index &&
            sendto(fd, &change, sizeof(change), 0, (struct sockaddr *)&kernel, sizeof(kernel)) == sizeof(change),
            "peer-link-move");
    struct { struct nlmsghdr head; struct nlmsgerr error; char tail[128]; } answer;
    struct pollfd pending = {.fd = fd, .events = POLLIN};
    require(poll(&pending, 1, 2000) == 1 && read(fd, &answer, sizeof(answer)) >= NLMSG_LENGTH(sizeof(answer.error))
            && answer.head.nlmsg_type == NLMSG_ERROR && answer.head.nlmsg_seq == 1 && !answer.error.error &&
            !close(fd), "peer-link-ack");
}

/* The peer namespace holds the far end of each link pair; its fd keeps it alive. */
static int peer_namespace(void)
{
    int ready[2], configured[2];
    require(!pipe2(ready, O_CLOEXEC) && !pipe2(configured, O_CLOEXEC), "peer-pipes");
    pid_t child = fork();
    require(child >= 0, "peer-fork");
    if (!child) {
        close(ready[0]);
        close(configured[1]);
        char byte;
        require(!unshare(CLONE_NEWNET) && write(ready[1], "N", 1) == 1 &&
                !ready_read(configured[0], &byte, 1, 5000) && byte == 'A', "peer-netns");
        interface("eth1", "198.18.10.2");
        interface("eth3", "198.18.11.2");
        _exit(0);
    }
    close(ready[1]);
    close(configured[0]);
    char byte, path[64];
    require(!ready_read(ready[0], &byte, 1, 5000) && byte == 'N' && !close(ready[0]), "peer-ready");
    snprintf(path, sizeof(path), "/proc/%d/ns/net", child);
    int ns = open(path, O_RDONLY | O_CLOEXEC);
    require(ns >= 0, "peer-namespace");
    move_link("eth1", child);
    move_link("eth3", child);
    require(write(configured[1], "A", 1) == 1 && !close(configured[1]) && !wait_child(child, "network-peer"),
            "peer-configured");
    return ns;
}

static struct sockaddr_in endpoint(const char *ip)
{
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(LOG_PORT)};
    require(inet_pton(AF_INET, ip, &addr.sin_addr) == 1, "endpoint");
    return addr;
}

static int listen_on(const char *ip)
{
    struct sockaddr_in addr = endpoint(ip);
    int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0), on = 1;
    /* A restarted listener rebinds while earlier accepted sessions sit in TIME_WAIT. */
    require(fd >= 0 && !setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on)) &&
            !bind(fd, (void *)&addr, sizeof(addr)) && !listen(fd, 1), "service-bind");
    return fd;
}

/* One fresh peer connection; listener < 0 asserts the old address is unreachable. */
static void session(int ns, int listener, const char *ip, const char *phase, unsigned cap)
{
    struct sockaddr_in addr = endpoint(ip);
    pid_t child = fork();
    require(child >= 0, "session-fork");
    if (!child) {
        require(!setns(ns, CLONE_NEWNET), "session-netns");
        int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
        require(fd >= 0, "session-socket");
        int rc = connect(fd, (void *)&addr, sizeof(addr));
        if (rc && errno == EINPROGRESS) {
            struct pollfd pending = {.fd = fd, .events = POLLOUT};
            if (poll(&pending, 1, listener < 0 ? 350 : 2000) == 0) {
                require(listener < 0, "session-connect-timeout");
                _exit(0);
            }
            int e;
            socklen_t length = sizeof(e);
            require(!getsockopt(fd, SOL_SOCKET, SO_ERROR, &e, &length), "session-connect-errno");
            errno = e;
            rc = e ? -1 : 0;
        }
        if (listener < 0) {
            require(rc && (errno == ETIMEDOUT || errno == ECONNREFUSED || errno == EHOSTUNREACH), "old-lease-connect");
            _exit(0);
        }
        require(!fcntl(fd, F_SETFL, 0), "session-blocking");
        char answer;
        require(!rc && write(fd, "P", 1) == 1 && !ready_read(fd, &answer, 1, 2000) && answer == 'A', "session-client");
        _exit(0);
    }
    if (listener >= 0) {
        struct pollfd pending = {.fd = listener, .events = POLLIN};
        require(poll(&pending, 1, 2000) == 1, "session-accept-ready");
        int fd = accept4(listener, NULL, NULL, SOCK_CLOEXEC);
        char request;
        require(fd >= 0 && !ready_read(fd, &request, 1, 2000) && request == 'P' &&
                write(fd, "A", 1) == 1 && !close(fd), "session-server");
    }
    require(!wait_child(child, "session"), "session-wait");
    event("session cap=%u phase=%s address=%s connected=%d", cap, phase, ip, listener >= 0);
}

static void alloc_file(const char *path, off_t size)
{
    int fd = open(path, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    require(fd >= 0 && !posix_fallocate(fd, 0, size) && !close(fd), "ring-preallocate");
}

/* Sink full: after the ring is preallocated, the log pool is filled until ENOSPC. */
static void prefill_logs(unsigned cap)
{
    int fd = open(PRESSURE, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    require(fd >= 0, "log-pressure-open");
    char page[4096];
    memset(page, 'P', sizeof(page));
    ssize_t count = 0;
    unsigned pages = 0;
    for (unsigned i = 0; i <= 16; i++) {
        count = write(fd, page, sizeof(page));
        if (count < 0) break;
        require(count == sizeof(page), "log-pressure-partial");
        pages++;
    }
    require(count < 0 && errno == ENOSPC && !close(fd), "log-pressure-enospc");
    event("log_pressure cap=%u errno=%d pages=%u", cap, ENOSPC, pages);
}

static struct ring_count ring_counts(void)
{
    struct ring_count counts;
    int fd = open(COUNTERS, O_RDONLY | O_CLOEXEC);
    require(fd >= 0 && read(fd, &counts, sizeof(counts)) == sizeof(counts) && !close(fd), "log-counts");
    return counts;
}

static void store_counts(struct ring_count counts)
{
    int fd = open(COUNTERS, O_WRONLY | O_CLOEXEC);
    require(fd >= 0 && pwrite(fd, &counts, sizeof(counts), 0) == sizeof(counts) && !close(fd), "log-counts-store");
}

/* Logger: in-place ring writes only. It creates no file. With the sink full, one
 * attempt to spill a record beyond the ring (an append to the existing pressure
 * file, needing a new block but no inode) is refused with ENOSPC and counted. */
static _Noreturn void logger(int stream, int go, unsigned cap)
{
    if (go >= 0) {
        char byte;
        require(!ready_read(go, &byte, 1, 10000) && byte == 'G', "logger-stall-release");
    }
    struct ring_count counts = ring_counts();
    int ring = open(RING, O_WRONLY | O_CLOEXEC);
    require(ring >= 0, "ring-open");
    char record[RECORD_SIZE];
    while (!transfer_exact(stream, record, sizeof(record), 0)) {
        off_t offset = (off_t)(counts.written % cap) * RECORD_SIZE;
        require(pwrite(ring, record, sizeof(record), offset) == sizeof(record), "ring-overwrite");
        if (counts.written >= cap) counts.overwritten++;
        counts.written++;
    }
    if (RESIDENT_CASE == LOG_FULL) {
        int f = open(PRESSURE, O_WRONLY | O_APPEND | O_CLOEXEC);
        require(f >= 0, "spill-open");
        ssize_t n = write(f, record, sizeof(record));
        require(n < 0 && errno == ENOSPC && !close(f), "spill-not-refused");
        counts.spill_refused++;
    }
    store_counts(counts);
    require(!close(ring), "ring-close");
    _exit(0);
}

/* Producer: one station-service instance. Non-blocking: a full pipe drops a record. */
static _Noreturn void producer(int stream, const char *phase, unsigned cap)
{
    unsigned dropped = 0;
    require(!fcntl(stream, F_SETFL, O_NONBLOCK), "producer-nonblock");
    for (unsigned i = 0; i < CYCLE_RECORDS; i++) {
        char record[RECORD_SIZE] = {0};
        snprintf(record, sizeof(record), "station cap=%u phase=%s record=%u", cap, phase, i);
        ssize_t n = write(stream, record, sizeof(record));
        if (n < 0 && errno == EAGAIN) dropped++;
        else require(n == sizeof(record), "producer-write");
        sleep_ms(1);
    }
    _exit(dropped);
}

struct cycle { pid_t producer, logger; int go; };

static struct cycle start_cycle(const char *phase, unsigned cap, int stall)
{
    int stream[2], go[2] = {-1, -1};
    struct cycle c = {0, 0, -1};
    require(!pipe2(stream, O_CLOEXEC) && (!stall || !pipe2(go, O_CLOEXEC)), "log-pipe");
    c.producer = fork();
    require(c.producer >= 0, "log-producer");
    if (!c.producer) {
        close(stream[0]);
        producer(stream[1], phase, cap);
    }
    c.logger = fork();
    require(c.logger >= 0, "logger-fork");
    if (!c.logger) {
        close(stream[1]);
        if (go[1] >= 0) close(go[1]);
        logger(stream[0], go[0], cap);
    }
    close(stream[0]);
    close(stream[1]);
    if (go[0] >= 0) close(go[0]);
    c.go = go[1];
    return c;
}

static void end_cycle(struct cycle c, const char *phase, unsigned cap)
{
    int status = wait_child(c.producer, "producer");
    require(WIFEXITED(status), "producer-status");
    if (c.go >= 0) require(write(c.go, "G", 1) == 1 && !close(c.go), "logger-release");
    require(!wait_child(c.logger, "logger"), "logger-wait");
    struct ring_count counts = ring_counts();
    counts.producer_dropped += WEXITSTATUS(status);
    store_counts(counts);
    event("ring cap=%u phase=%s records=%u overwritten=%u producer_dropped=%u dropped=%u spill_refused=%u "
          "payload=%u", cap, phase, counts.written, counts.overwritten, counts.producer_dropped,
          counts.overwritten + counts.producer_dropped, counts.spill_refused, cap * RECORD_SIZE);
}

static void log_capacity(int ns, int usb, unsigned cap)
{
    char phase[32];
    alloc_file(RING, (off_t)cap * RECORD_SIZE);
    alloc_file(COUNTERS, 4096);
    if (RESIDENT_CASE == LOG_FULL) prefill_logs(cap);
    snprintf(phase, sizeof(phase), "ring%u-ready", cap);
    sample(phase, LOGS, "logs");

    interface("eth2", "198.18.11.10");
    int lan = listen_on("198.18.11.10");
    struct cycle c = start_cycle("start", cap, 0);
    session(ns, usb, "198.18.10.1", "usb-start", cap);
    session(ns, lan, "198.18.11.10", "lan-start", cap);
    require(!close(lan), "expired-listener");
    end_cycle(c, "start", cap);

    /* Disconnect: the station instance restarts while the LAN lease is withdrawn.
     * With the sink full, the logger is also stalled so the producer must drop. */
    c = start_cycle("disconnect", cap, RESIDENT_CASE == LOG_FULL);
    interface("eth2", "198.18.11.254");
    session(ns, -1, "198.18.11.10", "lan-stale", cap);
    session(ns, usb, "198.18.10.1", "usb-disconnect", cap);
    end_cycle(c, "disconnect", cap);

    c = start_cycle("rebind", cap, 0);
    interface("eth2", "198.18.11.17");
    lan = listen_on("198.18.11.17");
    session(ns, lan, "198.18.11.17", "lan-rebind", cap);
    session(ns, usb, "198.18.10.1", "usb-rebind", cap);
    end_cycle(c, "rebind", cap);
    require(!close(lan), "rebind-listener");
    snprintf(phase, sizeof(phase), "ring%u-peak", cap);
    sample(phase, LOGS, "logs");
    if (cap == capacities[COUNT(capacities) - 1]) samples("peak"); /* largest ring, before release */

    require(!unlink(RING) && !unlink(COUNTERS) && (RESIDENT_CASE != LOG_FULL || !unlink(PRESSURE)), "ring-release");
    snprintf(phase, sizeof(phase), "ring%u-released", cap);
    sample(phase, LOGS, "logs");
}

static void resident_log_workload(void)
{
    int ns = peer_namespace();
    interface("eth0", "198.18.10.1");
    int usb = listen_on("198.18.10.1");
    for (size_t i = 0; i < COUNT(capacities); i++) log_capacity(ns, usb, capacities[i]);
    require(!close(usb) && !close(ns), "log-workload-stop");
}

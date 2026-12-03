/* M2 observer section. Included after network_result.h (and base1_result.h) in the RAM observer.
 * The observer keeps module loading (D1), the authenticated stream, the key and the return
 * child. Installed Debian owns the services. The observer admits one sealed supervisor,
 * independently checks each phase it is asked to sign, and signs phase, final and the
 * return chain on the original stream. */
#include <sys/un.h>
#include "m2_proto.h"

#define M2_PHASE_BODY 284
#define M2_PHASE_SIZE (M2_PHASE_BODY + 32)
#define M2_FINISH_BODY 148
#define M2_FINISH_SIZE (M2_FINISH_BODY + 32)
#define M2_FINAL_BODY 504
#define M2_FINAL_SIZE (M2_FINAL_BODY + 32)
#define M2_KIND_PHASE 40
#define M2_KIND_FINISH 41
#define M2_KIND_FINAL 42

/* Observer check bits carried in each phase frame. */
#define M2_CHK_SUPERVISOR 0x01U
#define M2_CHK_NAMESPACE 0x02U
#define M2_CHK_ADDRESS 0x04U
#define M2_CHK_CARRIER 0x08U
#define M2_CHK_LAN_LISTENER 0x10U
#define M2_CHK_ROUTE 0x20U
#define M2_CHK_USB_LISTENER 0x40U

static int m2_server = -1, m2_bind_error = ENOTCONN;

/* Called before the coordinator is forked: the supervisor can never race the admission socket. */
static void m2_admission_bind(void)
{
    struct sockaddr_un address;
    socklen_t size = m2_address(&address);
    int fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (fd < 0) { m2_bind_error = errno; return; }
    if (bind(fd, (struct sockaddr *)&address, size) || listen(fd, 1)) { m2_bind_error = errno; close(fd); return; }
    m2_server = fd;
    m2_bind_error = 0;
}

struct m2_state {
    int conn, pidfd, watch_fd;
    pid_t sup, owner;
    uint64_t sup_start, ns;
    uint32_t phases, terminal, terminal_errno, ok[3];
    uint32_t usb_ip, usb_errno, module_errno;
    struct m2_msg slots[3], stopped, done;
    int slot_seen[3], stopped_seen, done_seen;
    uint32_t phase_flags, phase_tasks, stopped_ms;
    uint8_t last[M2_PHASE_SIZE];
};

static int m2_same(const char *a, const char *b)
{
    struct stat x, y;
    return !stat(a, &x) && !stat(b, &y) && x.st_dev == y.st_dev && x.st_ino == y.st_ino;
}

static int m2_stat_fields(pid_t pid, int *ppid, uint64_t *start)
{
    char path[64], buf[1024];
    snprintf(path, sizeof(path), "/proc/%d/stat", (int)pid);
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return errno;
    ssize_t n = read(fd, buf, sizeof(buf) - 1);
    close(fd);
    if (n <= 0) return EIO;
    buf[n] = 0;
    char *p = strrchr(buf, ')');
    if (!p) return EIO;
    unsigned long long s = 0;
    int parent = 0;
    /* fields 3.. : state ppid pgrp session tty tpgid flags minflt cminflt majflt cmajflt utime stime
     * cutime cstime priority nice threads itrealvalue starttime */
    if (sscanf(p + 2, "%*c %d %*d %*d %*d %*d %*u %*u %*u %*u %*u %*u %*u %*d %*d %*d %*d %*d %*d %llu",
               &parent, &s) != 2) return EIO;
    if (ppid) *ppid = parent;
    if (start) *start = s;
    return 0;
}

static uint64_t m2_pidns(pid_t pid)
{
    char path[64];
    struct stat st;
    snprintf(path, sizeof(path), "/proc/%d/ns/pid", (int)pid);
    return stat(path, &st) ? 0 : (uint64_t)st.st_ino;
}

/* Tasks whose PID namespace is `ns`, counted from the initial namespace's /proc. */
static uint32_t m2_ns_tasks(uint64_t ns)
{
    if (!ns) return M2_COUNT_UNKNOWN;
    DIR *d = opendir("/proc");
    uint32_t n = 0;
    if (!d) return M2_COUNT_UNKNOWN;
    for (;;) {
        errno = 0;
        struct dirent *e = readdir(d);
        if (!e) { if (errno) n = M2_COUNT_UNKNOWN; break; }
        char *end;
        long pid = strtol(e->d_name, &end, 10);
        if (*end || pid <= 0) continue;
        uint64_t id = m2_pidns((pid_t)pid);
        if (!id && errno != ENOENT && errno != ESRCH) { n = M2_COUNT_UNKNOWN; break; }
        if (id == ns) n++;
    }
    closedir(d);
    return n;
}

static pid_t m2_only_child(void)
{
    DIR *d = opendir("/proc");
    pid_t found = 0;
    int count = 0;
    if (!d) return 0;
    struct dirent *e;
    while ((e = readdir(d))) {
        char *end;
        long pid = strtol(e->d_name, &end, 10);
        int ppid;
        if (*end || pid <= 1 || m2_stat_fields((pid_t)pid, &ppid, NULL) || ppid != getpid()) continue;
        found = (pid_t)pid;
        count++;
    }
    closedir(d);
    return count == 1 ? found : 0;
}

static int m2_alive(int pidfd)
{
    struct pollfd p = {pidfd, POLLIN, 0};
    return pidfd >= 0 && poll(&p, 1, 0) == 0;
}

static int m2_supervisor_ok(struct m2_state *s)
{
    char path[64];
    int ppid;
    uint64_t start;
    if (!m2_alive(s->pidfd) || m2_stat_fields(s->sup, &ppid, &start) || ppid != 1 || start != s->sup_start) return 0;
    snprintf(path, sizeof(path), "/proc/%d/exe", (int)s->sup);
    if (!m2_same(path, "/network/service-supervisor")) return 0;
    snprintf(path, sizeof(path), "/proc/%d/root", (int)s->sup);
    return m2_same(path, "/proc/1/root") && m2_alive(s->pidfd);
}

static int m2_listening(uint32_t ip)
{
    FILE *f = fopen("/proc/net/tcp", "re");
    char line[256];
    int found = 0;
    if (!f) return -1;
    while (fgets(line, sizeof(line), f)) {
        unsigned addr, port, state;
        if (sscanf(line, " %*d: %8X:%4X %*8X:%*4X %2X", &addr, &port, &state) == 3 &&
            state == 0x0A && port == 2222 && addr == ip) found = 1;
    }
    fclose(f);
    return found;
}

/* wlan0 rows in the main route table; `connected` counts the direct subnet row. */
static unsigned m2_routes(uint32_t ip, uint32_t mask, unsigned *connected)
{
    FILE *f = fopen("/proc/net/route", "re");
    char line[256], iface[32];
    unsigned rows = 0;
    *connected = 0;
    if (!f) return ~0U;
    while (fgets(line, sizeof(line), f)) {
        unsigned dest, gw, flags, m;
        if (sscanf(line, "%31s %X %X %X %*d %*d %*d %X", iface, &dest, &gw, &flags, &m) != 5 || strcmp(iface, "wlan0"))
            continue;
        rows++;
        if (gw == 0 && m == mask && dest == (ip & mask)) (*connected)++;
    }
    int failed = ferror(f);
    if (fclose(f) || failed) { *connected = 0; return ~0U; }
    return rows;
}

struct m2_link_sample {
    uint32_t ip, mask;
    unsigned flags;
    int flags_error, address_error, carrier_error;
    unsigned carrier;
};

static void m2_wlan(struct m2_link_sample *link)
{
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    struct ifreq r = {0};
    char buf[8];
    size_t n = 0;
    if (fd < 0) {
        link->flags_error = link->address_error = link->carrier_error = errno;
        return;
    }
    snprintf(r.ifr_name, sizeof(r.ifr_name), "wlan0");
    if (ioctl(fd, SIOCGIFFLAGS, &r)) link->flags_error = errno;
    else link->flags = (unsigned short)r.ifr_flags;
    if (ioctl(fd, SIOCGIFADDR, &r)) link->address_error = errno;
    else {
        link->ip = ((struct sockaddr_in *)&r.ifr_addr)->sin_addr.s_addr;
        if (ioctl(fd, SIOCGIFNETMASK, &r)) link->address_error = errno;
        else link->mask = ((struct sockaddr_in *)&r.ifr_netmask)->sin_addr.s_addr;
    }
    close(fd);
    link->carrier_error = read_small("/sys/class/net/wlan0/carrier", buf, sizeof(buf), &n);
    if (!link->carrier_error) {
        if (n == 2 && buf[1] == '\n' && (buf[0] == '0' || buf[0] == '1'))
            link->carrier = buf[0] == '1';
        else link->carrier_error = EBADMSG;
    }
}
static uint32_t m2_checks(struct m2_state *s, const struct m2_msg *m)
{
    uint32_t bits = 0;
    unsigned connected = 0;
    struct m2_link_sample link = {0};
    uint32_t phase = m->v[P_PHASE];
    s->phase_tasks = m2_ns_tasks(s->ns);
    if (m2_supervisor_ok(s)) bits |= M2_CHK_SUPERVISOR;
    int ppid;
    if (s->owner > 0 && m2_pidns(s->owner) == s->ns && s->ns != m2_pidns(getpid()) &&
        !m2_stat_fields(s->owner, &ppid, NULL) && ppid == s->sup && s->phase_tasks >= 1 && s->phase_tasks < M2_COUNT_UNKNOWN) bits |= M2_CHK_NAMESPACE;
    m2_wlan(&link);
    s->phase_flags = link.flags;
    unsigned rows = m2_routes(m->v[P_IP], m->v[P_MASK], &connected);
    if (phase == M2_DOWN) {
        if (link.address_error == EADDRNOTAVAIL) bits |= M2_CHK_ADDRESS;
        if (!link.flags_error && !(link.flags & IFF_UP) &&
            (link.carrier_error == EINVAL || (!link.carrier_error && !link.carrier))) bits |= M2_CHK_CARRIER;
        if (m2_listening(m->v[P_OLD_IP]) == 0) bits |= M2_CHK_LAN_LISTENER;
        if (rows == 0) bits |= M2_CHK_ROUTE;
    } else {
        if (!link.address_error && link.ip == m->v[P_IP] && link.mask == m->v[P_MASK]) bits |= M2_CHK_ADDRESS;
        if (!link.flags_error && (link.flags & IFF_UP) && !link.carrier_error && link.carrier) bits |= M2_CHK_CARRIER;
        if (m2_listening(m->v[P_IP]) == 1 &&
            (phase != M2_REBOUND || m->v[P_OLD_IP] == m->v[P_IP] || m2_listening(m->v[P_OLD_IP]) == 0))
            bits |= M2_CHK_LAN_LISTENER;
        if (connected == 1) bits |= M2_CHK_ROUTE;
    }
    if (phase != M2_REBOUND && !s->usb_errno && m2_listening(s->usb_ip) == 1) bits |= M2_CHK_USB_LISTENER;
    return bits;
}

static uint32_t m2_required(struct m2_state *s, uint32_t phase)
{
    uint32_t bits = M2_CHK_SUPERVISOR | M2_CHK_NAMESPACE | M2_CHK_ADDRESS | M2_CHK_CARRIER |
                    M2_CHK_LAN_LISTENER | M2_CHK_ROUTE;
    return phase != M2_REBOUND && !s->usb_errno ? bits | M2_CHK_USB_LISTENER : bits;
}

static void m2_chain(const uint8_t *frame, size_t size)
{
    uint8_t hashes[64];
    memcpy(hashes, ml030_result_digest, 32);
    g_hash(frame, size, hashes + 32);
    g_hash(hashes, sizeof(hashes), ml030_result_digest);
}

/* Sign and send one phase frame; on success it becomes the chain head. */
static int m2_phase_frame(int client, const uint8_t *witness, struct m2_state *s, const struct m2_msg *m,
                          uint32_t status, uint32_t err, uint32_t checks, uint64_t when)
{
    uint8_t f[M2_PHASE_SIZE] = {0};
    memcpy(f, "G0QM2PH2", 8);
    memcpy(f + 8, witness + 8, 128);
    g_put64(f + 136, when);
    g_put32(f + 144, m->v[P_PHASE]);
    g_put32(f + 148, status);
    g_put32(f + 152, err);
    g_put32(f + 156, status ? 0 : m->v[P_GEN]);
    if (!status && m->v[P_PHASE] != M2_DOWN) {
        memcpy(f + 160, &m->v[P_IP], 4); memcpy(f + 164, &m->v[P_GW], 4); memcpy(f + 168, &m->v[P_MASK], 4);
    }
    g_put32(f + 172, checks);
    g_put32(f + 176, (uint32_t)s->sup);
    g_put64(f + 180, s->sup_start);
    g_put64(f + 188, s->ns);
    g_put32(f + 196, s->phase_tasks);
    g_put32(f + 200, s->module_errno);
    g_put32(f + 204, s->usb_errno);
    g_put32(f + 208, m->v[P_ASSOC_EVENTS]);
    g_put32(f + 212, m->v[P_CARRIER]);
    g_put32(f + 216, s->phase_flags);
    g_put32(f + 220, m->v[P_DOWN_SAMPLES]);
    g_put32(f + 224, m->v[P_BFREE]); g_put32(f + 228, m->v[P_FFREE]); g_put32(f + 232, m->v[P_BLOCKS]);
    g_put32(f + 236, m->v[P_FILES]); g_put32(f + 240, m->v[P_BSIZE]);
    if (m->v[P_PHASE] == M2_DOWN) memcpy(f + 244, &m->v[P_OLD_IP], 4);
    memcpy(f + 248, ml030_result_digest, 32); /* predecessor: the running return chain */
    g_put32(f + 280, !status && m->v[P_PHASE] == M2_REBOUND ? m->v[P_REASSOC_MS] : 0);
    g_tag(f + M2_PHASE_BODY, canary_key, canary_id, M2_KIND_PHASE, f, M2_PHASE_BODY);
#ifdef CANARY_H0_VM
    dprintf(2, "G0Q_VM_M2_PHASE phase=%u status=%u errno=%u checks=0x%x at=%llu\n", m->v[P_PHASE], status, err,
            checks, (unsigned long long)when);
#endif
    int rc = 0;
    if (status) rc = transfer(client, f, sizeof(f), 1);
    else if (send(client, f, sizeof(f), MSG_DONTWAIT | MSG_NOSIGNAL) != (ssize_t)sizeof(f)) rc = EIO;
    if (!rc) {
        m2_chain(f, sizeof(f));
        memcpy(s->last, f, sizeof(f));
        s->phases++;
    }
    return rc;
}

static uint64_t m2_phase_deadline(uint32_t phase)
{
    return phase == M2_BASELINE_READY ? M2_ADMIT_MS : phase == M2_DOWN ? M2_DOWN_MS : M2_LEASE2_MS;
}

static int m2_admit(struct m2_state *s, int client, const uint8_t *witness)
{
    if (m2_server < 0) return m2_bind_error ? m2_bind_error : ENOTCONN;
    int e = 0;
    for (;;) {
        uint64_t now = now_ms();
        if (now >= M2_ADMIT_MS) { e = ETIMEDOUT; break; }
        struct pollfd p = {m2_server, POLLIN, 0};
        int rc = poll(&p, 1, (int)(M2_ADMIT_MS - now));
        if (rc < 0 && errno == EINTR) continue;
        if (rc <= 0) { e = rc ? errno : ETIMEDOUT; break; }
        s->conn = accept4(m2_server, NULL, NULL, SOCK_CLOEXEC);
        e = s->conn < 0 ? errno : 0;
        break;
    }
    close(m2_server);
    m2_server = -1; /* exactly one admitted peer */
    if (e) return e;
    struct ucred peer;
    socklen_t size = sizeof(peer);
    if (getsockopt(s->conn, SOL_SOCKET, SO_PEERCRED, &peer, &size) || size != sizeof(peer) ||
        peer.uid || peer.gid || peer.pid <= 1) return EACCES;
    s->sup = peer.pid;
    s->pidfd = (int)syscall(SYS_pidfd_open, s->sup, 0);
    int ppid;
    if (s->pidfd < 0 || m2_stat_fields(s->sup, &ppid, &s->sup_start)) return ESRCH;
    if (!m2_supervisor_ok(s)) return EPERM;
    struct m2_msg hello, admit;
    uint64_t until = now_ms() + 2000;
    struct pollfd p = {s->conn, POLLIN, 0};
    if (poll(&p, 1, (int)(until - now_ms())) != 1 || recv(s->conn, &hello, sizeof(hello), 0) != sizeof(hello) ||
        hello.type != M2_HELLO || hello.v[H_PID] != (uint32_t)s->sup || hello.v[H_VERSION] != 1) return EPROTO;
    memset(&admit, 0, sizeof(admit));
    admit.type = M2_ADMIT;
    admit.v[A_MODULE_ERRNO] = s->module_errno;
    admit.v[A_USB_ERRNO] = s->usb_errno;
    struct in_addr a;
    if (inet_pton(AF_INET, canary_host_ip, &a) == 1) admit.v[A_USB_PEER] = a.s_addr;
    admit.v[A_USB_LOCAL] = s->usb_ip;
    admit.v[A_OBSERVER_PID] = (uint32_t)getpid();
    admit.v[A_RECOVERY_PID] = (uint32_t)m2_only_child();
    memcpy(&admit.v[A_BOOT0], witness + 104, 16);
    admit.v[A_ADMITTED_MS] = (uint32_t)now_ms();
    if (!m2_supervisor_ok(s) || send(s->conn, &admit, sizeof(admit), MSG_NOSIGNAL) != sizeof(admit)) return EPIPE;
    (void)client;
    return 0;
}

/* Accept one read-only anonymous stop FIFO from the admitted service owner.
 * Receiving an fd does not open a path or read any object contents. */
static int m2_receive_watch(int conn)
{
    struct pollfd ready = {conn, POLLIN, 0};
    if (poll(&ready, 1, 1000) != 1) return -1;
    char token = 0;
    struct iovec io = {&token, 1};
    union { struct cmsghdr align; char bytes[CMSG_SPACE(sizeof(int))]; } control = {0};
    struct msghdr msg = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = control.bytes,
                         .msg_controllen = sizeof(control.bytes)};
    ssize_t n = recvmsg(conn, &msg, MSG_CMSG_CLOEXEC | MSG_DONTWAIT);
    if (n < 0) return -1;
    int fd = -1, count = 0;
    for (struct cmsghdr *c = CMSG_FIRSTHDR(&msg); c; c = CMSG_NXTHDR(&msg, c)) {
        if (c->cmsg_level != SOL_SOCKET || c->cmsg_type != SCM_RIGHTS) continue;
        size_t bytes = c->cmsg_len - CMSG_LEN(0);
        for (size_t i = 0; i + sizeof(int) <= bytes; i += sizeof(int)) {
            int received;
            memcpy(&received, CMSG_DATA(c) + i, sizeof(int));
            if (++count == 1) fd = received;
            else close(received);
        }
    }
    if (fd < 0) return -1;
    struct stat st;
    int flags = fcntl(fd, F_GETFL);
    if (n != 1 || token != 'W' || count != 1 || msg.msg_flags & (MSG_CTRUNC | MSG_TRUNC) ||
        flags < 0 || (flags & O_ACCMODE) != O_RDONLY || !(flags & O_NONBLOCK) ||
        fstat(fd, &st) || !S_ISFIFO(st.st_mode)) { close(fd); return -1; }
    return fd;
}

static int m2_finish_valid(const uint8_t *finish, struct m2_state *s)
{
    uint8_t hash[32], tag[32];
    static const uint8_t empty[32];
    g_hash(s->last, sizeof(s->last), hash);
    g_tag(tag, canary_key, canary_id, M2_KIND_FINISH, finish, M2_FINISH_BODY);
    if (memcmp(finish, "G0QM2FN1", 8) || !g_equal(finish + 8, hash, 32) || !g_equal(finish + M2_FINISH_BODY, tag, 32))
        return 0;
    for (unsigned i = 0; i < 3; i++) {
        uint32_t disposition = g_u32(finish + 40 + 36 * i);
        int offered = s->ok[i]; /* slot i opens with phase i+1 published OK */
        if (disposition > 2 || (disposition == 0) != !offered || g_equal(finish + 44 + 36 * i, empty, 32)) return 0;
    }
    return 1;
}

static int installed_m2_result(int client, const uint8_t *witness)
{
    struct m2_state s;
    memset(&s, 0, sizeof(s));
    s.conn = s.pidfd = s.watch_fd = -1;
    char peer[INET_ADDRSTRLEN];
    struct in_addr usb;
    s.module_errno = network_root_dev ? (uint32_t)installed_modules() : ENODEV;
    s.usb_errno = network_root_dev ? (uint32_t)base1_usb_peer(client, peer) : ENODEV;
    if (inet_pton(AF_INET, canary_device_ip, &usb) == 1) s.usb_ip = usb.s_addr;
#ifdef CANARY_H0_VM
    if (network_root_dev) { base1_vm_prefill(); base1_vm_prefill_inodes(); }
    dprintf(2, "G0Q_VM_M2_MODULES errno=%u usb=%u\n", s.module_errno, s.usb_errno);
#endif
    struct m2_msg m;
    uint64_t when;
    int rc = 0;
    int admitted = network_root_dev ? m2_admit(&s, client, witness) : ENODEV;
    if (admitted) {
        memset(&m, 0, sizeof(m));
        m.v[P_PHASE] = M2_BASELINE_READY;
        s.terminal = M2_ADMISSION_FAILED;
        s.terminal_errno = (uint32_t)admitted;
        if (m2_server >= 0) { close(m2_server); m2_server = -1; }
        if ((rc = m2_phase_frame(client, witness, &s, &m, M2_ADMISSION_FAILED, (uint32_t)admitted, 0, now_ms()))) return rc;
    } else {
        uint32_t next = M2_BASELINE_READY;
        for (;;) {
            uint64_t now = now_ms(), until = M2_DONE_MS;
            if (!s.terminal && next <= M2_REBOUND && m2_phase_deadline(next) < until) until = m2_phase_deadline(next);
            if (now >= until) {
                if (!s.terminal && next <= M2_REBOUND) {
                    /* The owner missed a phase deadline: a terminal, signed lateness record. */
                    memset(&m, 0, sizeof(m));
                    m.v[P_PHASE] = next;
                    s.terminal = M2_PHASE_LATE; s.terminal_errno = ETIMEDOUT;
                    if ((rc = m2_phase_frame(client, witness, &s, &m, M2_PHASE_LATE, ETIMEDOUT, 0, now_ms()))) return rc;
                    continue;
                }
                break;
            }
            struct pollfd p = {s.conn, POLLIN, 0};
            int got = poll(&p, 1, (int)(until - now));
            if (got < 0 && errno == EINTR) continue;
            if (got <= 0) continue;
            ssize_t n = recv(s.conn, &m, sizeof(m), 0);
            if (n != sizeof(m)) break;
            struct m2_msg reply;
            memset(&reply, 0, sizeof(reply));
            reply.type = M2_ACK;
            if (m.type == M2_OWNER) {
                s.owner = (pid_t)m.v[O_OWNER_PID];
                s.ns = m2_pidns(s.owner);
                continue; /* no reply: the owner has not started yet */
            } else if (m.type == M2_WATCH && s.owner > 0 && s.ns && s.watch_fd < 0 && !s.phases) {
                s.watch_fd = m2_receive_watch(s.conn);
                if (s.watch_fd < 0) reply.type = M2_NAK;
            } else if (m.type == M2_PHASE) {
                uint32_t status = m.v[P_STATUS], err = m.v[P_ERRNO];
                uint32_t checks = m2_checks(&s, &m);
                if (s.terminal || m.v[P_PHASE] != next) {
                    reply.type = M2_NAK;
                } else {
                    int locked = 0;
                    if (!status) {
                        struct pollfd stop = {s.watch_fd, POLLIN, 0};
                        if (s.watch_fd < 0 || flock(s.watch_fd, LOCK_EX | LOCK_NB)) {
                            status = M2_OBSERVER_MISMATCH; err = EAGAIN;
                        } else {
                            locked = 1;
                            if (poll(&stop, 1, 0) != 0) { status = M2_OBSERVER_MISMATCH; err = ECANCELED; }
                        }
                    }
                    if (!status && (checks & m2_required(&s, next)) != m2_required(&s, next)) {
                        status = M2_OBSERVER_MISMATCH; err = EPROTO;
                    }
                    when = now_ms();
                    if (!status && when >= m2_phase_deadline(next)) { status = M2_PHASE_LATE; err = ETIMEDOUT; }
                    if (!status && next == M2_REBOUND && (!m.v[P_REASSOC_MS] ||
                        m.v[P_REASSOC_MS] >= M2_REASSOC_MS || m.v[P_REASSOC_MS] > when)) {
                        status = M2_OBSERVER_MISMATCH; err = EPROTO;
                    }
                    if (status && locked) { flock(s.watch_fd, LOCK_UN); locked = 0; }
                    rc = m2_phase_frame(client, witness, &s, &m, status, err, checks, when);
                    if (locked && flock(s.watch_fd, LOCK_UN)) return errno;
                    if (rc) return rc;
                    if (!status) s.ok[next - 1] = 1;
                    if (status) { s.terminal = status; s.terminal_errno = err; reply.type = m.v[P_STATUS] ? M2_ACK : M2_NAK; }
                    reply.v[K_PUBLISHED_MS] = (uint32_t)when;
                    next++;
                }
            } else if (m.type == M2_SLOT && m.v[S_INDEX] < 3 && !s.slot_seen[m.v[S_INDEX]] && s.ok[m.v[S_INDEX]]) {
                s.slots[m.v[S_INDEX]] = m;
                s.slot_seen[m.v[S_INDEX]] = 1;
            } else if (m.type == M2_STOPPED && !s.stopped_seen) {
                s.stopped = m; s.stopped_seen = 1;
                s.stopped_ms = (uint32_t)now_ms();
            } else if (m.type == M2_DONE && !s.done_seen) {
                s.done = m; s.done_seen = 1;
                break;
            } else {
                reply.type = M2_NAK;
            }
            if (m.type != M2_DONE) (void)send(s.conn, &reply, sizeof(reply), MSG_NOSIGNAL | MSG_DONTWAIT);
        }
    }
    /* The supervisor is reaped by installed init; its private namespace must be empty. */
    uint32_t exited = 0;
    if (s.pidfd >= 0) {
        struct pollfd p = {s.pidfd, POLLIN, 0};
        exited = poll(&p, 1, 2000) == 1;
    }
    uint32_t survivors = m2_ns_tasks(s.ns);
#ifdef CANARY_H0_VM
    dprintf(2, "G0Q_VM_M2_LIFECYCLE phases=%u terminal=%u stopped=%d done=%d exited=%u ns_tasks=%u at=%llu\n",
            s.phases, s.terminal, s.stopped_seen, s.done_seen, exited, survivors, (unsigned long long)now_ms());
#endif
    uint8_t finish[M2_FINISH_SIZE], final[M2_FINAL_SIZE] = {0};
    deadline = M2_FINAL_MS;
    if ((rc = transfer(client, finish, sizeof(finish), 0))) return rc;
#ifdef CANARY_H0_VM
    dprintf(2, "G0Q_VM_M2_FINISH valid=%d\n", m2_finish_valid(finish, &s));
#endif
    if (!m2_finish_valid(finish, &s)) return EPROTO;
    memcpy(final, "G0QM2FL4", 8);
    memcpy(final + 8, witness + 8, 128);
    g_hash(finish, sizeof(finish), final + 144);
    for (unsigned i = 0; i < 3; i++)
        for (unsigned j = 0; j < 7; j++) g_put32(final + 176 + 28 * i + 4 * j, s.slots[i].v[S_OPENED + j]);
    static const unsigned life[] = {T_STATION, T_SUPPLICANT, T_DHCP1, T_DHCP2, T_USB_LISTENER, T_LAN_LISTENER};
    for (unsigned j = 0; j < 6; j++) g_put32(final + 260 + 4 * j, s.stopped.v[life[j]]);
    g_put32(final + 284, s.done.v[D_OWNER_WAIT]);
    g_put32(final + 288, survivors | (s.stopped.v[T_SURVIVORS] << 16));
    g_put32(final + 292, exited | ((uint32_t)s.stopped_seen << 1) | ((uint32_t)s.done_seen << 2));
    g_put32(final + 296, s.stopped.v[T_STATUS]);
    g_put32(final + 300, s.stopped.v[T_ORPHANS]);
    static const unsigned cap[] = {T_READY_BFREE, T_READY_FFREE, T_PEAK_BFREE, T_PEAK_FFREE, T_STOP_BFREE,
                                   T_STOP_FFREE, T_BLOCKS, T_FILES, T_BSIZE};
    for (unsigned j = 0; j < 9; j++) g_put32(final + 304 + 4 * j, s.stopped.v[cap[j]]);
    for (unsigned j = 0; j < 8; j++) g_put32(final + 340 + 4 * j, s.stopped.v[T_PROBE_RAN + j]);
    g_put32(final + 372, s.phases);
    g_put32(final + 376, s.terminal);
#if defined(CANARY_H0_VM) && defined(G0Q_BASE_V1_VM_GATE)
    int sample = base1_gate_words("/vm-final-gate", final + 384);
#else
    int sample = base1_gate_words("/sys/module/g0q_ml030/parameters/handoff_final_gate", final + 384);
#endif
    g_put32(final + 380, (uint32_t)sample);
    g_put32(final + 488, s.terminal_errno);
    g_put32(final + 492, s.stopped_ms);
    g_put32(final + 496, s.stopped.v[T_ASSOC_TOTAL]);
    g_put32(final + 500, s.stopped.v[T_MONITOR_ERRNO]);
    g_put64(final + 136, now_ms());
    g_tag(final + M2_FINAL_BODY, canary_key, canary_id, M2_KIND_FINAL, final, M2_FINAL_BODY);
    rc = transfer(client, final, sizeof(final), 1);
    if (!rc) { m2_chain(finish, sizeof(finish)); m2_chain(final, sizeof(final)); }
    if (s.watch_fd >= 0) close(s.watch_fd);
    if (s.conn >= 0) close(s.conn);
    if (s.pidfd >= 0) close(s.pidfd);
    deadline = M2_RETURN_MS; /* early return must be dispatched by 465 s */
    return rc;
}

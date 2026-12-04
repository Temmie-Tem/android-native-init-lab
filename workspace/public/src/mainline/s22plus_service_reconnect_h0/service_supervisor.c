/* M2 sealed service supervisor. Installed SysVinit starts it once from the installed
 * inittab. It does no service work before the RAM observer's admission record arrives,
 * which happens only after the post-exec root/exe join. It then creates one private
 * PID + mount namespace whose init (the owner) parents the station worker and the two
 * listener parents. Workers run with a reduced capability bounding set and cannot name
 * the observer or its recovery child: they live in a child PID namespace with a fresh
 * procfs. Nothing here signals pid -1 or a foreign process group; signals go to owned
 * children through pidfds, or to a session's own process group. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/capability.h>
#include <linux/reboot.h>
#include <net/if.h>
#include <netinet/in.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "m2_proto.h"
#include "lan-peer.h"
#include "supervisor_confinement.h"

#define BB "/run/net/busybox"
#define C(x) (1ULL << (x))
/* Kept capabilities (each justified in the phase-1 report):
 * NET_ADMIN  supplicant/nl80211, `ip link set`, address configuration and flush
 * NET_RAW    udhcpc packet socket, ping, SO_BINDTODEVICE on the listeners
 * SETUID/SETGID  sshd privilege separation and the fixed UID/GID 1000 challenge
 * SYS_CHROOT sshd privilege-separation chroot into /run/sshd
 * KILL       owner/listener teardown of session trees that include UID 1000 processes */
#define KEEP_STATION (C(CAP_NET_ADMIN) | C(CAP_NET_RAW))
#define KEEP_LISTENER (C(CAP_NET_RAW) | C(CAP_SETUID) | C(CAP_SETGID) | C(CAP_SYS_CHROOT) | C(CAP_KILL))
#define KEEP_OWNER (KEEP_STATION | KEEP_LISTENER)

#ifdef M2_WIRED_FIXTURE
static const int vm = 1;
static char vm_case[32];
#else
static const int vm = 0;
#endif
static uint64_t now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t)) return UINT64_MAX;
    return (uint64_t)t.tv_sec * 1000 + (uint64_t)t.tv_nsec / 1000000;
}
#define LOG(...) dprintf(2, "G0Q_M2 " __VA_ARGS__)

static int is_case(const char *name)
{
#ifdef M2_WIRED_FIXTURE
    return !strcmp(vm_case, name);
#else
    (void)name;
    return 0;
#endif
}

/* ---------- capabilities ---------- */
/* Reduce the bounding set to `bset`, then the permitted/effective sets to `held` and the
 * inheritable set to `bset`. Dropping from the bounding set needs CAP_SETPCAP in `held`'s
 * predecessor, so the owner keeps CAP_SETPCAP (never in any bounding set) until its own
 * children have narrowed themselves. Exec'd programs never receive it. */
static int drop_caps(uint64_t bset, uint64_t held)
{
    for (int cap = 0; cap <= 63; cap++) {
        if (bset & C(cap)) continue;
        if (prctl(PR_CAPBSET_READ, cap, 0, 0, 0) == 1 && prctl(PR_CAPBSET_DROP, cap, 0, 0, 0)) return errno;
    }
    struct __user_cap_header_struct head = {_LINUX_CAPABILITY_VERSION_3, 0};
    struct __user_cap_data_struct data[2];
    memset(data, 0, sizeof(data));
    for (int i = 0; i < 2; i++) {
        data[i].effective = data[i].permitted = (uint32_t)(held >> (32 * i));
        data[i].inheritable = (uint32_t)(bset >> (32 * i));
    }
    if (syscall(SYS_capset, &head, data)) return errno;
    return 0;
}

/* ---------- pidfds and process trees ---------- */
static int pidfd_open_(pid_t pid) { return (int)syscall(SYS_pidfd_open, pid, 0); }
static int pidfd_signal(pid_t pid, int sig)
{
    int fd = pidfd_open_(pid);
    if (fd < 0) return errno;
    int rc = syscall(SYS_pidfd_send_signal, fd, sig, NULL, 0) ? errno : 0;
    close(fd);
    return rc;
}

static pid_t parent_of(pid_t pid)
{
    char path[64], buf[512];
    snprintf(path, sizeof(path), "/proc/%d/stat", (int)pid);
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    ssize_t n = read(fd, buf, sizeof(buf) - 1);
    close(fd);
    if (n <= 0) return -1;
    buf[n] = 0;
    char *p = strrchr(buf, ')');
    int ppid;
    if (!p || sscanf(p + 1, " %*c %d", &ppid) != 1) return -1;
    return ppid;
}

/* Signal (sig > 0) or count (sig == 0) every descendant of `ancestor` in this PID namespace. */
static unsigned tree(pid_t ancestor, int sig)
{
    DIR *d = opendir("/proc");
    unsigned count = 0;
    if (!d) return M2_COUNT_UNKNOWN;
    struct dirent *e;
    for (;;) {
        errno = 0;
        e = readdir(d);
        if (!e) { if (errno) count = M2_COUNT_UNKNOWN; break; }
        char *end;
        long pid = strtol(e->d_name, &end, 10);
        if (*end || pid <= 1 || pid == ancestor) continue;
        pid_t p = (pid_t)pid;
        for (int depth = 0; depth < 64 && p > 1; depth++) {
            errno = 0;
            p = parent_of(p);
            if (p < 0 && errno != ENOENT && errno != ESRCH) { closedir(d); return M2_COUNT_UNKNOWN; }
            if (p > 1 && p != ancestor && depth == 63) { closedir(d); return M2_COUNT_UNKNOWN; }
            if (p == ancestor) {
                count++;
                if (sig) pidfd_signal((pid_t)pid, sig);
                break;
            }
        }
    }
    closedir(d);
    return count;
}

/* Wait for one owned child until `until`; returns 0 and the raw status, or ETIMEDOUT. */
static int wait_until(pid_t pid, int *status, uint64_t until)
{
    for (;;) {
        pid_t got = waitpid(pid, status, WNOHANG);
        if (got == pid) return 0;
        if (got < 0 && errno != EINTR) return errno;
        if (now_ms() >= until) return ETIMEDOUT;
        usleep(20000);
    }
}

/* TERM then KILL an owned child (and its descendants), reaping it. */
static int stop_child(pid_t pid, int *status, unsigned grace_ms)
{
    if (pid <= 0) return 0;
    pid_t waited;
    do { waited = waitpid(pid, status, WNOHANG); } while (waited < 0 && errno == EINTR);
    if (waited < 0) return errno;
    if (!waited) {
        tree(pid, SIGTERM);
        pidfd_signal(pid, SIGTERM);
        if (wait_until(pid, status, now_ms() + grace_ms)) {
            tree(pid, SIGKILL);
            pidfd_signal(pid, SIGKILL);
            return wait_until(pid, status, now_ms() + 2000);
        }
    }
    return 0;
}

/* ---------- local records ---------- */
static int msg_send(int fd, const struct m2_msg *m)
{
    return send(fd, m, sizeof(*m), MSG_NOSIGNAL) == (ssize_t)sizeof(*m) ? 0 : (errno ? errno : EIO);
}

static int msg_recv(int fd, struct m2_msg *m, uint64_t until)
{
    for (;;) {
        uint64_t now = now_ms();
        if (now >= until) return ETIMEDOUT;
        struct pollfd p = {fd, POLLIN, 0};
        int rc = poll(&p, 1, (int)(until - now));
        if (rc < 0 && errno == EINTR) continue;
        if (rc < 0) return errno;
        if (!rc) return ETIMEDOUT;
        ssize_t n = recv(fd, m, sizeof(*m), 0);
        if (n < 0 && errno == EINTR) continue;
        if (n == 0) return EPIPE;
        if (n != (ssize_t)sizeof(*m)) return EPROTO;
        return 0;
    }
}

static struct m2_msg make(uint8_t type)
{
    struct m2_msg m;
    memset(&m, 0, sizeof(m));
    m.type = type;
    return m;
}

/* ---------- small helpers ---------- */
static int read_line(const char *path, char *buf, size_t size)
{
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return errno;
    ssize_t n = read(fd, buf, size - 1);
    int e = n < 0 ? errno : 0;
    close(fd);
    if (e) return e;
    buf[n] = 0;
    char *lf = strchr(buf, '\n');
    if (lf) *lf = 0;
    return 0;
}

static char *const *service_env(void)
{
    static char *const env[] = {"PATH=/run/net:/usr/sbin:/usr/bin", "LD_LIBRARY_PATH=/run/net/lib", "LANG=C", NULL};
    return env;
}

/* Fork/exec with stdout to `out_fd` (or /dev/null) and stdin/stderr on /dev/null. */
static pid_t spawn(char *const argv[], char *const envp[], int out_fd)
{
    pid_t pid = fork();
    if (pid) return pid;
    int null = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (null < 0 || dup2(null, 0) < 0 || dup2(out_fd >= 0 ? out_fd : null, 1) < 0 || dup2(null, 2) < 0) _exit(126);
    if (syscall(SYS_close_range, 3, ~0U, 0)) _exit(126);
    sigset_t none;
    sigemptyset(&none);
    sigprocmask(SIG_SETMASK, &none, NULL);
    signal(SIGPIPE, SIG_DFL);
    execve(argv[0], argv, envp);
    _exit(127);
}

/* Run a short helper, capturing at most `size` bytes of stdout; returns raw status or -errno. */
static int run(char *const argv[], char *buf, size_t size, unsigned timeout_ms)
{
    int pipefd[2];
    if (pipe2(pipefd, O_CLOEXEC)) return -errno;
    pid_t pid = spawn(argv, service_env(), pipefd[1]);
    close(pipefd[1]);
    if (pid < 0) { close(pipefd[0]); return -ECHILD; }
    size_t used = 0;
    uint64_t until = now_ms() + timeout_ms;
    for (;;) {
        uint64_t now = now_ms();
        if (now >= until) break;
        struct pollfd p = {pipefd[0], POLLIN, 0};
        int rc = poll(&p, 1, (int)(until - now));
        if (rc < 0 && errno == EINTR) continue;
        if (rc <= 0) break;
        char scratch[256];
        ssize_t n = read(pipefd[0], buf && used < size - 1 ? buf + used : scratch,
                         buf && used < size - 1 ? size - 1 - used : sizeof(scratch));
        if (n <= 0) break;
        if (buf && used < size - 1) used += (size_t)n;
    }
    close(pipefd[0]);
    if (buf) buf[used] = 0;
    int status = 0;
    if (wait_until(pid, &status, until)) { stop_child(pid, &status, 200); return -ETIMEDOUT; }
    return status;
}

static int sh_ok(char *const argv[], unsigned timeout_ms)
{
    int st = run(argv, NULL, 0, timeout_ms);
    return st == 0 ? 0 : st < 0 ? -st : EIO;
}

struct capacity { uint32_t bfree, ffree, blocks, files, bsize; };
static int sample(struct capacity *c)
{
    struct statvfs s;
    if (statvfs("/run", &s)) return errno;
    c->bfree = (uint32_t)s.f_bfree; c->ffree = (uint32_t)s.f_ffree;
    c->blocks = (uint32_t)s.f_blocks; c->files = (uint32_t)s.f_files; c->bsize = (uint32_t)s.f_bsize;
    return 0;
}

static int if_flags(const char *name, unsigned *flags)
{
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return errno;
    struct ifreq r;
    memset(&r, 0, sizeof(r));
    snprintf(r.ifr_name, sizeof(r.ifr_name), "%s", name);
    int e = ioctl(fd, SIOCGIFFLAGS, &r) ? errno : 0;
    close(fd);
    if (!e) *flags = (unsigned)(unsigned short)r.ifr_flags;
    return e;
}

/* Lower-up: IFF_UP and a sysfs carrier of exactly 1 (a down interface reads EINVAL). */
static int lower_up(const char *name)
{
    char path[96], buf[32];
    unsigned flags = 0;
    if (if_flags(name, &flags) || !(flags & IFF_UP)) return 0;
    snprintf(path, sizeof(path), "/sys/class/net/%s/carrier", name);
    if (read_line(path, buf, sizeof(buf))) return 0;
    return !strcmp(buf, "1");
}

static uint32_t carrier_obs(const char *name)
{
    char path[96], buf[32];
    snprintf(path, sizeof(path), "/sys/class/net/%s/carrier", name);
    int e = read_line(path, buf, sizeof(buf));
    if (e) return M2_CARRIER_ERRNO | (uint32_t)e;
    if (!strcmp(buf, "0")) return 0;
    if (!strcmp(buf, "1")) return 1;
    return M2_CARRIER_ERRNO | EBADMSG;
}

/* Return an observation error separately from a measured link state. */
static int outage_link(unsigned *flags, uint32_t *carrier, int *down)
{
    int error = if_flags("wlan0", flags);
    if (error) return error;
#ifdef M2_WIRED_FIXTURE
    *carrier = carrier_obs(is_case("outage-read-error") ? "m2-absent" : "wlan0");
#else
    *carrier = carrier_obs("wlan0");
#endif
    if ((*carrier & M2_CARRIER_ERRNO) &&
        !(*carrier == (M2_CARRIER_ERRNO | EINVAL) && !(*flags & IFF_UP)))
        return (int)(*carrier & ~M2_CARRIER_ERRNO);
    *down = !(*flags & IFF_UP) && *carrier != 1;
    return 0;
}

static int if_addr(const char *name, struct in_addr *ip, struct in_addr *mask)
{
    int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return errno;
    struct ifreq r;
    memset(&r, 0, sizeof(r));
    snprintf(r.ifr_name, sizeof(r.ifr_name), "%s", name);
    int e = ioctl(fd, SIOCGIFADDR, &r) ? errno : 0;
    if (!e) {
        *ip = ((struct sockaddr_in *)&r.ifr_addr)->sin_addr;
        if (mask) e = ioctl(fd, SIOCGIFNETMASK, &r) ? errno : 0;
        if (!e && mask) *mask = ((struct sockaddr_in *)&r.ifr_netmask)->sin_addr;
    }
    close(fd);
    return e;
}

static unsigned route_rows(const char *name)
{
    FILE *f = fopen("/proc/net/route", "re");
    char line[256], iface[32];
    unsigned rows = 0;
    if (!f) return ~0U;
    while (fgets(line, sizeof(line), f))
        if (sscanf(line, "%31s", iface) == 1 && !strcmp(iface, name)) rows++;
    int failed = ferror(f);
    if (fclose(f) || failed) return ~0U;
    return rows;
}

/* =========================================================================================
 * Station worker: foreground supplicant, per-generation foreground renewable udhcpc,
 * one `ip link` outage. Commands from the owner on `ctl`. */
/* Only the station holds the write end after startup. Its closure is a sticky
 * stop notification to every listener, including on unexpected worker exit. */
static int station_pipe[2] = {-1, -1};

static int station_stopped(void)
{
    struct pollfd stop = {station_pipe[0], POLLIN, 0};
    int rc;
    do { rc = poll(&stop, 1, 0); } while (rc < 0 && errno == EINTR);
    return station_pipe[0] < 0 || rc != 0;
}

struct station {
    int ctl, mon, req, dhcp_out;
    pid_t supplicant, dhcp;
    int dhcp_gen;
    char nonce[2][33];
    uint32_t events, events_at_down, down_samples, violation, reassoc_ms;
    int outage_error, monitor_error;
    unsigned association_limit;
    int sup_status, dhcp_status[2];
    char bssid[32];
    struct in_addr ip, gw, mask;
    char line[512];
    size_t used;
};

static int wpa_open(struct station *s)
{
    struct sockaddr_un a = {.sun_family = AF_UNIX};
    snprintf(a.sun_path, sizeof(a.sun_path), "/run/wpa_supplicant/wlan0");
    for (int i = 0; i < 2; i++) {
        int fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
        struct sockaddr_un self = {.sun_family = AF_UNIX};
        if (fd < 0) return errno;
        if (bind(fd, (void *)&self, sizeof(sa_family_t)) || connect(fd, (void *)&a, sizeof(a))) {
            int e = errno; close(fd); return e;
        }
        if (i) s->mon = fd; else s->req = fd;
    }
    return 0;
}

static int wpa_request(struct station *s, const char *cmd, char *reply, size_t size)
{
    if (s->req < 0) return ENOTCONN;
    if (send(s->req, cmd, strlen(cmd), 0) < 0) return errno;
    uint64_t until = now_ms() + 2000;
    for (;;) {
        uint64_t now = now_ms();
        if (now >= until) return ETIMEDOUT;
        struct pollfd p = {s->req, POLLIN, 0};
        if (poll(&p, 1, (int)(until - now)) <= 0) continue;
        ssize_t n = recv(s->req, reply, size - 1, 0);
        if (n < 0) return errno;
        reply[n] = 0;
        if (reply[0] == '<') continue; /* unsolicited event on the request socket */
        return 0;
    }
}

/* Drain association events from the attached monitor socket. */
static int stop_monitor(struct station *s, int error)
{
    if (!s->monitor_error) {
        s->monitor_error = error;
        if (station_pipe[1] >= 0) {
            unsigned char stop = 1;
            ssize_t wrote;
            do { wrote = write(station_pipe[1], &stop, 1); } while (wrote < 0 && errno == EINTR);
            if (wrote != 1) { close(station_pipe[1]); station_pipe[1] = -1; }
        }
    }
    return s->monitor_error;
}

static int read_events(struct station *s, int shutting_down)
{
    char buf[4096];
    if (!s->association_limit) return 0;
    if (s->mon < 0) return stop_monitor(s, ENOTCONN);
    for (;;) {
        ssize_t n = recv(s->mon, buf, sizeof(buf) - 1, MSG_DONTWAIT | MSG_TRUNC);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) break;
        if (n <= 0 || n >= (ssize_t)sizeof(buf)) return stop_monitor(s, ENODATA);
        buf[n] = 0;
        if (strstr(buf, "CTRL-EVENT-CONNECTED") && s->events < 3) {
            s->events++;
            if (s->events > s->association_limit) stop_monitor(s, EOVERFLOW);
        }
        if (!shutting_down && strstr(buf, "CTRL-EVENT-TERMINATING")) stop_monitor(s, ENOTCONN);
    }
    return s->monitor_error;
}

static int inspect_monitor(struct station *s)
{
    if (s->association_limit && !s->monitor_error) {
        siginfo_t info = {0};
        if (s->supplicant <= 0 || waitid(P_PID, s->supplicant, &info, WEXITED | WNOHANG | WNOWAIT) ||
            info.si_pid) return stop_monitor(s, ENOTCONN);
    }
    return read_events(s, 0);
}

/* The observer locks the other pipe description only for its stop check
 * and nonblocking signed publication. No actor waits for a peer under that lock. */
static int wpa_events(struct station *s)
{
    if (s->monitor_error || !s->association_limit) return s->monitor_error;
    if (flock(station_pipe[1], LOCK_EX)) return stop_monitor(s, errno);
    int error = inspect_monitor(s);
    if (station_pipe[1] >= 0 && flock(station_pipe[1], LOCK_UN)) return stop_monitor(s, errno);
    return error;
}

static int wpa_field(const char *status, const char *key, char *out, size_t size)
{
    size_t len = strlen(key);
    int found = 0;
    for (const char *p = status; p && *p; ) {
        const char *lf = strchr(p, '\n');
        size_t n = lf ? (size_t)(lf - p) : strlen(p);
        if (n > len && !strncmp(p, key, len) && p[len] == '=') {
            if (found) return 0;
            snprintf(out, size, "%.*s", (int)(n - len - 1), p + len + 1);
            found = 1;
        }
        p = lf ? lf + 1 : NULL;
    }
    return found;
}

/* COMPLETED with the selected network. On the handset: exactly one matching SSID, WPA2-PSK
 * or SAE, a BSSID. In the QEMU model the wired driver has no SSID or BSSID. */
static int associated(struct station *s, char *bssid, size_t size)
{
    char status[2048], v[128], ssid[64];
    if (wpa_request(s, "STATUS", status, sizeof(status))) return 0;
    if (!wpa_field(status, "wpa_state", v, sizeof(v)) || strcmp(v, "COMPLETED")) return 0;
    if (vm) { snprintf(bssid, size, "wired"); return lower_up("wlan0"); }
    if (read_line("/run/net/ssid", ssid, sizeof(ssid)) || !wpa_field(status, "ssid", v, sizeof(v)) || strcmp(v, ssid))
        return 0;
    if (!wpa_field(status, "key_mgmt", v, sizeof(v)) || (strcmp(v, "WPA2-PSK") && strcmp(v, "SAE"))) return 0;
    if (!wpa_field(status, "bssid", bssid, size) || !bssid[0]) return 0;
    return lower_up("wlan0");
}

/* A failed STATUS read cannot witness a disconnected station. */
static int station_state(struct station *s, char *state, size_t size)
{
    char status[2048];
    int e = wpa_request(s, "STATUS", status, sizeof(status));
    if (e) return e;
    return wpa_field(status, "wpa_state", state, size) && state[0] ? 0 : EBADMSG;
}

#ifdef M2_WIRED_FIXTURE
/* The wired supplicant has no radio loss to observe. Drive its real control
 * interface in the VM and still require a STATUS transition and a new event. */
static int wired_command(struct station *s, const char *command)
{
    char reply[64];
    int e = wpa_request(s, command, reply, sizeof(reply));
    if (e) return e;
    return strcmp(reply, "OK\n") == 0 ? 0 : EPROTO;
}
#endif

static int endpoint_ready(void)
{
    if (vm) return 1;
    char a[PATH_MAX], b[PATH_MAX], v[32];
    ssize_t n;
    const char *ep = "/sys/bus/pci/devices/0000:01:00.0";
    if (access("/sys/bus/pci/devices/0000:01:00.0/net/wlan0", F_OK)) return 0;
    if (!realpath("/sys/class/net/wlan0/device", a) || !realpath(ep, b) || strcmp(a, b)) return 0;
    if (!realpath("/sys/bus/pci/devices/0000:01:00.0/driver", a) || strcmp(a, "/sys/bus/pci/drivers/brcmfmac")) return 0;
    if (read_line("/sys/bus/pci/devices/0000:01:00.0/vendor", v, sizeof(v)) || strcmp(v, "0x14e4")) return 0;
    if (read_line("/sys/bus/pci/devices/0000:01:00.0/device", v, sizeof(v)) || strcmp(v, "0x4441")) return 0;
    char out[512];
    char *const iw[] = {"/run/net/iw", "dev", "wlan0", "info", NULL};
    if (run(iw, out, sizeof(out), 3000)) return 0;
    (void)n;
    return strstr(out, "\ttype managed\n") != NULL;
}

static void random_hex(char out[33])
{
    unsigned char raw[16];
    int fd = open("/dev/urandom", O_RDONLY | O_CLOEXEC);
    if (fd < 0 || read(fd, raw, sizeof(raw)) != sizeof(raw)) memset(raw, 0x5a, sizeof(raw));
    if (fd >= 0) close(fd);
    for (int i = 0; i < 16; i++) snprintf(out + 2 * i, 3, "%02x", raw[i]);
}

/* One complete line from the DHCP client's stdout (client and lease hook), or 0. */
static int dhcp_line(struct station *s, char *out, size_t size)
{
    for (;;) {
        char *lf = memchr(s->line, '\n', s->used);
        if (lf) {
            size_t n = (size_t)(lf - s->line);
            snprintf(out, size, "%.*s", (int)n, s->line);
            memmove(s->line, lf + 1, s->used - n - 1);
            s->used -= n + 1;
            return 1;
        }
        if (s->dhcp_out < 0) return 0;
        if (s->used == sizeof(s->line)) s->used = 0;
        ssize_t n = read(s->dhcp_out, s->line + s->used, sizeof(s->line) - s->used);
        if (n <= 0) return 0;
        s->used += (size_t)n;
    }
}

static int start_dhcp(struct station *s, int gen)
{
    int pipefd[2];
    if (pipe2(pipefd, O_CLOEXEC | O_NONBLOCK)) return errno;
    random_hex(s->nonce[gen - 1]);
    char g[16], n[64], r[64];
    snprintf(g, sizeof(g), "G0Q_GEN=%d", gen);
    snprintf(n, sizeof(n), "G0Q_NONCE=%s", s->nonce[gen - 1]);
    /* VM fixture only: a stale callback reports the previous generation's nonce. */
    snprintf(r, sizeof(r), "G0Q_REPORT_NONCE=%s", gen == 2 && is_case("stale-callback") ? s->nonce[0] : s->nonce[gen - 1]);
    char *const env[] = {"PATH=/run/net:/usr/sbin:/usr/bin", "LANG=C", g, n, r, NULL};
    char *const argv[] = {BB, "udhcpc", "-f", "-i", "wlan0", "-s", "/run/net/m2-lease", "-t", "4", "-T", "2",
                          "-A", "2", NULL};
    s->dhcp = spawn(argv, env, pipefd[1]);
    close(pipefd[1]);
    if (s->dhcp < 0) { close(pipefd[0]); return ECHILD; }
    s->dhcp_out = pipefd[0];
    s->dhcp_gen = gen;
    s->used = 0;
    return 0;
}

static void end_dhcp(struct station *s)
{
    if (s->dhcp > 0 && stop_child(s->dhcp, &s->dhcp_status[s->dhcp_gen - 1], 2000))
        s->dhcp_status[s->dhcp_gen - 1] = M2_WAIT_UNKNOWN;
    s->dhcp = 0;
    if (s->dhcp_out >= 0) close(s->dhcp_out);
    s->dhcp_out = -1;
}

/* Wait for the generation's bound callback and validate it; returns status, errno via *err. */
static int lease(struct station *s, int gen, uint64_t until, int *err)
{
    char line[256];
    if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
    int e = start_dhcp(s, gen);
    if (e) { *err = e; return M2_STATION_FAILED; }
    while (now_ms() < until) {
        if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
        int st;
        if (waitpid(s->dhcp, &st, WNOHANG) == s->dhcp) {
            s->dhcp_status[gen - 1] = st; s->dhcp = 0;
            *err = ECHILD; return M2_STATION_FAILED;
        }
        if (!dhcp_line(s, line, sizeof(line))) { usleep(50000); continue; }
        char tag[16], nonce[64], event[16], ip[32], mask[32], router[32];
        int got_gen;
        int fields = sscanf(line, "%15s %d %63s %15s %31s %31s %31s", tag, &got_gen, nonce, event, ip, mask, router);
        if (fields < 4 || strcmp(tag, "G0QLEASE")) continue;
        if (vm) LOG("lease gen=%d %s\n", gen, line);
        if (got_gen != gen || strcmp(nonce, s->nonce[gen - 1])) {
            LOG("lease_stale gen=%d got=%d\n", gen, got_gen);
            *err = ESTALE; return M2_LEASE_REJECTED;
        }
        if (!strcmp(event, "reject")) { *err = EBADMSG; return M2_LEASE_REJECTED; }
        if (strcmp(event, "bound") || fields != 7) continue;
        struct in_addr have, have_mask;
        if (inet_pton(AF_INET, ip, &s->ip) != 1 || inet_pton(AF_INET, mask, &s->mask) != 1 ||
            inet_pton(AF_INET, router, &s->gw) != 1 || if_addr("wlan0", &have, &have_mask) ||
            have.s_addr != s->ip.s_addr || have_mask.s_addr != s->mask.s_addr) { *err = EBADMSG; return M2_LEASE_REJECTED; }
        /* Direct connected route to the gateway on wlan0, then an on-link echo. */
        char out[512], want[48];
        char *const route[] = {BB, "ip", "route", "get", router, NULL};
        if (run(route, out, sizeof(out), 3000)) { *err = EHOSTUNREACH; return M2_STATION_FAILED; }
        snprintf(want, sizeof(want), "%s dev wlan0 ", router);
        if (strncmp(out, want, strlen(want)) || strstr(out, " via ")) { *err = EHOSTUNREACH; return M2_STATION_FAILED; }
        char *const ping[] = {BB, "ping", "-I", "wlan0", "-c", "2", "-W", "2", "-w", "5", router, NULL};
        int ps = run(ping, out, sizeof(out), 7000);
        snprintf(want, sizeof(want), "bytes from %s:", router);
        if (ps != 0 || !strstr(out, want)) { *err = EHOSTUNREACH; return M2_STATION_FAILED; }
        *err = 0;
        return M2_OK;
    }
    *err = ETIMEDOUT;
    return M2_STATION_FAILED;
}

static int station_start(struct station *s, int *err)
{
    uint64_t until = M2_ADMIT_MS - 4000;
    char *const down[] = {BB, "ip", "link", "set", "eth1", "down", NULL};
    char *const name[] = {BB, "ip", "link", "set", "eth1", "name", "wlan0", NULL};
    char *const up[] = {BB, "ip", "link", "set", "wlan0", "up", NULL};
    if (vm && ((*err = sh_ok(down, 3000)) || (*err = sh_ok(name, 3000)))) return M2_STATION_FAILED;
    while (!endpoint_ready()) {
        if (now_ms() >= until) { *err = ETIMEDOUT; return M2_STATION_FAILED; }
        sleep(1);
    }
    if ((*err = sh_ok(up, 3000))) return M2_STATION_FAILED;
    if (mkdir("/run/wpa_supplicant", 0700) && errno != EEXIST) { *err = errno; return *err == ENOSPC ? M2_RUN_EXHAUSTED : M2_OBSERVER_MISMATCH; }
    char *const argv[] = {"/run/net/wpa_supplicant", "-W", "-i", "wlan0", "-D", vm ? "wired" : "nl80211", "-c",
                          vm ? "/run/net/vm-wired.conf" : "/run/net/station.conf", NULL};
    s->supplicant = spawn(argv, service_env(), -1);
    if (s->supplicant < 0) { *err = ECHILD; return M2_STATION_FAILED; }
    while (wpa_open(s)) {
        if (now_ms() >= until || waitpid(s->supplicant, &s->sup_status, WNOHANG) == s->supplicant) {
            *err = ENOTCONN; return M2_STATION_FAILED;
        }
        usleep(100000);
    }
    char reply[64];
    if (send(s->mon, "ATTACH", 6, 0) < 0) { *err = errno; return M2_STATION_FAILED; }
    struct pollfd monitor = {s->mon, POLLIN, 0};
    if (poll(&monitor, 1, 2000) != 1 || recv(s->mon, reply, sizeof(reply), 0) != 3 ||
        memcmp(reply, "OK\n", 3)) { *err = EPROTO; return M2_OBSERVER_MISMATCH; }
    s->association_limit = 1;
    if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
    if ((*err = wpa_request(s, "ENABLE_NETWORK 0", reply, sizeof(reply))) || strcmp(reply, "OK\n")) {
        if (!*err) *err = EPROTO;
        return M2_OBSERVER_MISMATCH;
    }
    for (;;) {
        if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
        if (s->events > 1) { *err = EOVERFLOW; return M2_OBSERVER_MISMATCH; }
        if (s->events == 1) {
            if (!associated(s, s->bssid, sizeof(s->bssid))) { *err = ENODATA; return M2_OBSERVER_MISMATCH; }
            break;
        }
        if (now_ms() >= until) { *err = ETIMEDOUT; return M2_STATION_FAILED; }
        usleep(200000);
    }
    return lease(s, 1, until, err);
}

static int station_outage(struct station *s, uint32_t *carrier, uint32_t *flags, int *err)
{
    char line[256];
    /* Retire generation 1: release (deconfig hook removes the address and its connected route), reap. */
    if (s->dhcp > 0) {
        pidfd_signal(s->dhcp, SIGUSR2);
        int deconfigured = 0;
        for (uint64_t t = now_ms() + 3000; now_ms() < t && !deconfigured;) {
            if (dhcp_line(s, line, sizeof(line))) {
                char want[96];
                snprintf(want, sizeof(want), "G0QLEASE 1 %s deconfig", s->nonce[0]);
                deconfigured = !strcmp(line, want);
            } else usleep(50000);
        }
        end_dhcp(s);
    }
    if (!is_case("carrier-stuck")) {
        char *const down[] = {BB, "ip", "link", "set", "wlan0", "down", NULL};
        if ((*err = sh_ok(down, 3000))) return M2_OBSERVER_MISMATCH;
#ifdef M2_WIRED_FIXTURE
        if ((*err = wired_command(s, "DISCONNECT"))) return M2_OBSERVER_MISMATCH;
#endif
    }
    uint64_t until = now_ms() + 3000;
    for (;;) {
        unsigned f = 0;
        int carrier_down = 0;
        if ((*err = outage_link(&f, carrier, &carrier_down))) return M2_OBSERVER_MISMATCH;
        *flags = f;
        struct in_addr ip;
        int address_error = if_addr("wlan0", &ip, NULL);
        if (address_error && address_error != EADDRNOTAVAIL) { *err = address_error; return M2_OBSERVER_MISMATCH; }
        unsigned routes = route_rows("wlan0");
        if (routes == ~0U) { *err = EIO; return M2_OBSERVER_MISMATCH; }
        int no_addr = address_error == EADDRNOTAVAIL;
        int no_route = !routes;
        char state[64];
        if ((*err = station_state(s, state, sizeof(state)))) return M2_OBSERVER_MISMATCH;
        int not_completed = strcmp(state, "COMPLETED");
        if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
        if (carrier_down && no_addr && no_route && not_completed) break;
        if (now_ms() >= until) {
            *err = EBUSY;
            return !carrier_down ? M2_CARRIER_NOT_DROPPED : (!no_addr || !no_route) ? M2_DECONFIG_INCOMPLETE
                                                                                     : M2_STALE_ASSOCIATION;
        }
        usleep(100000);
    }
    if (s->events != 1) { *err = EPROTO; return M2_OBSERVER_MISMATCH; }
    s->events_at_down = s->events;
    *err = 0;
    return M2_OK;
}

/* Between DOWN and RECONNECT: carrier 0 and no association, sampled every 250 ms. */
static void down_sample(struct station *s)
{
    if (wpa_events(s)) return;
    char state[64];
    unsigned flags = 0;
    uint32_t carrier = 0;
    int down = 0;
    if (flock(station_pipe[1], LOCK_EX)) { stop_monitor(s, errno); return; }
    int e = outage_link(&flags, &carrier, &down);
    if (!e) e = station_state(s, state, sizeof(state));
    if (!e && (!down || !strcmp(state, "COMPLETED") || s->events != s->events_at_down)) e = EPROTO;
    if (e) s->outage_error = stop_monitor(s, e);
    if (station_pipe[1] >= 0 && flock(station_pipe[1], LOCK_UN)) stop_monitor(s, errno);
    s->down_samples++;
}

static int station_reconnect(struct station *s, int *err)
{
    if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
    if (s->outage_error) { *err = s->outage_error; return M2_OBSERVER_MISMATCH; }
    if (s->violation) { *err = EALREADY; return M2_STALE_ASSOCIATION; }
    if (now_ms() >= M2_REASSOC_MS) { *err = ETIMEDOUT; return M2_PHASE_LATE; }
    s->association_limit = 2;
    char *const up[] = {BB, "ip", "link", "set", "wlan0", "up", NULL};
    if ((*err = sh_ok(up, 3000))) return M2_OBSERVER_MISMATCH;
#ifdef M2_WIRED_FIXTURE
    /* This wired-only control holds the supplicant disconnected for the complete
     * timeout window. Lowering a virtual carrier alone can still emit CONNECTED. */
    if (!is_case("held-disconnected") && (*err = wired_command(s, "RECONNECT"))) return M2_OBSERVER_MISMATCH;
#endif
    uint64_t up_ms = now_ms();
    int reassociated = 0;
    char bssid[32];
    for (;;) {
        if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
        if (s->events > 2) { *err = EOVERFLOW; return M2_OBSERVER_MISMATCH; }
        if (s->events == 2 && s->events_at_down == 1) {
#ifdef M2_WIRED_FIXTURE
            if (is_case("rebound-status-lost")) { *err = EIO; return M2_OBSERVER_MISMATCH; }
#endif
            if (!associated(s, bssid, sizeof(bssid))) { *err = ENODATA; return M2_OBSERVER_MISMATCH; }
#ifdef M2_WIRED_FIXTURE
            if (is_case("late-reassoc")) {
                while (now_ms() < M2_REASSOC_MS) {
                    if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
                    usleep(10000);
                }
            }
#endif
            uint64_t verified = now_ms();
            if (verified >= M2_REASSOC_MS) { *err = ETIMEDOUT; return M2_PHASE_LATE; }
            s->reassoc_ms = (uint32_t)verified;
            break;
        }
        char state[64];
        if ((*err = station_state(s, state, sizeof(state)))) return M2_OBSERVER_MISMATCH;
        if (!reassociated && now_ms() < M2_REASSOC_MS && now_ms() >= up_ms + 10000 && !strcmp(state, "COMPLETED") &&
            s->events == s->events_at_down) {
            char reply[64];
            if ((*err = wpa_events(s))) return M2_OBSERVER_MISMATCH;
            if (s->events != s->events_at_down) continue;
            if (now_ms() >= M2_REASSOC_MS) { *err = ETIMEDOUT; return M2_PHASE_LATE; }
            *err = wpa_request(s, "REASSOCIATE", reply, sizeof(reply));
            if (*err || strcmp(reply, "OK\n")) { if (!*err) *err = EPROTO; return M2_OBSERVER_MISMATCH; }
            reassociated = 1;
        }
        if (now_ms() >= M2_REASSOC_MS) {
            if (!strcmp(state, "DISCONNECTED") || !strcmp(state, "SCANNING") ||
                !strcmp(state, "INACTIVE") || !strcmp(state, "INTERFACE_DISABLED")) {
                *err = ETIMEDOUT;
                return M2_REASSOCIATION_TIMEOUT;
            }
            *err = ENODATA;
            return M2_OBSERVER_MISMATCH;
        }
        usleep(200000);
    }
    snprintf(s->bssid, sizeof(s->bssid), "%s", bssid);
    int st = lease(s, 2, M2_LEASE2_MS - 3000, err);
    if (st) {
        char *const flush[] = {BB, "ip", "-4", "addr", "flush", "dev", "wlan0", NULL};
        end_dhcp(s);
        sh_ok(flush, 3000);
    }
    return st;
}

static void station_stop(struct station *s)
{
    if (s->supplicant > 0 && s->association_limit && !s->monitor_error) {
        char reply[64];
        int e = wpa_events(s);
        if (!e) e = wpa_request(s, "TERMINATE", reply, sizeof(reply));
        if (e || strcmp(reply, "OK\n")) stop_monitor(s, e ? e : EPROTO);
    }
    end_dhcp(s);
    if (s->supplicant > 0 && stop_child(s->supplicant, &s->sup_status, 3000)) s->sup_status = M2_WAIT_UNKNOWN;
    read_events(s, 1);
    s->supplicant = 0;
    int st;
    while (waitpid(-1, &st, WNOHANG) > 0) {}
}

/* Synchronize the production monitor with each prospective slot announcement. */
static int station_checkpoint(struct station *s, unsigned phase)
{
#ifdef M2_WIRED_FIXTURE
    if ((phase == M2_REBOUND && is_case("monitor-loss-before-lan2")) ||
        (phase == M2_DOWN && is_case("monitor-loss-before-usb"))) {
        close(s->mon);
        s->mon = -1;
    }
    if ((phase == M2_REBOUND && is_case("extra-before-lan2")) ||
        (phase == M2_BASELINE_READY && is_case("extra-before-lan1"))) {
        /* Generate real unsolicited monitor datagrams with the wired test peer. */
        if (wired_command(s, "DISCONNECT") || wired_command(s, "RECONNECT")) return EPROTO;
        uint64_t until = now_ms() + 3000;
        while (now_ms() < until) {
            int e = wpa_events(s);
            if (e) return e;
            usleep(20000);
        }
        return ETIMEDOUT;
    }
#else
    (void)phase;
#endif
    return wpa_events(s);
}

static int station_main(int ctl)
{
    struct station s;
    memset(&s, 0, sizeof(s));
    s.sup_status = s.dhcp_status[0] = s.dhcp_status[1] = M2_NOT_STARTED;
    s.ctl = ctl; s.mon = s.req = s.dhcp_out = -1;
    prctl(PR_SET_CHILD_SUBREAPER, 1);
    if (drop_caps(KEEP_STATION, KEEP_STATION)) _exit(90);
    close(station_pipe[0]); station_pipe[0] = -1;
    int waiting_reconnect = 0;
    for (;;) {
        struct m2_msg m, r;
        uint64_t until = now_ms() + 100;
        int e = msg_recv(ctl, &m, until);
        if (e == ETIMEDOUT) {
            if (!s.monitor_error && s.association_limit) {
                if (waiting_reconnect) down_sample(&s);
                else wpa_events(&s);
            }
            if (s.monitor_error && s.supplicant > 0) station_stop(&s);
            continue;
        }
        if (e) { station_stop(&s); _exit(91); }
        int err = 0, st;
        if (m.type != 'Z' && wpa_events(&s)) {
            station_stop(&s);
            r = make('F'); r.v[0] = M2_OBSERVER_MISMATCH; r.v[1] = s.monitor_error;
            msg_send(ctl, &r);
            continue;
        }
        switch (m.type) {
        case 'G':
            err = station_checkpoint(&s, m.v[0]);
            r = make(err ? 'F' : 'G'); r.v[0] = M2_OBSERVER_MISMATCH; r.v[1] = err;
            if (err) station_stop(&s);
            msg_send(ctl, &r);
            break;
#ifdef M2_WIRED_FIXTURE
        case 'J':
            if (!is_case("loss-after-checkpoint")) _exit(92);
            close(s.mon); s.mon = -1;
            err = wpa_events(&s);
            r = make('J'); r.v[0] = err;
            msg_send(ctl, &r);
            break;
#endif
        case 'B': /* bring up, associate, generation-1 lease */
            st = station_start(&s, &err);
            r = make(st ? 'F' : 'L');
            r.v[0] = st; r.v[1] = err; r.v[2] = 1; r.v[3] = s.ip.s_addr; r.v[4] = s.gw.s_addr; r.v[5] = s.mask.s_addr;
            r.v[6] = s.events;
            msg_send(ctl, &r);
            break;
        case 'O': { /* outage */
            if (is_case("worker-death")) _exit(70);
            uint32_t carrier = 0, flags = 0;
            st = station_outage(&s, &carrier, &flags, &err);
            r = make(st ? 'F' : 'W');
            r.v[0] = st; r.v[1] = err; r.v[2] = carrier; r.v[3] = flags; r.v[4] = s.events;
            msg_send(ctl, &r);
            waiting_reconnect = !st;
            break; }
        case 'R':
            waiting_reconnect = 0;
            st = station_reconnect(&s, &err);
            r = make(st ? 'F' : 'L');
            r.v[0] = st; r.v[1] = err; r.v[2] = 2; r.v[3] = s.ip.s_addr; r.v[4] = s.gw.s_addr; r.v[5] = s.mask.s_addr;
            r.v[6] = s.events; r.v[7] = s.down_samples; r.v[8] = s.violation; r.v[9] = s.reassoc_ms;
            msg_send(ctl, &r);
            break;
        case 'Z':
            station_stop(&s);
            r = make('Z');
            r.v[0] = s.sup_status; r.v[1] = s.dhcp_status[0]; r.v[2] = s.dhcp_status[1]; r.v[3] = s.monitor_error && s.monitor_error != EOVERFLOW ? UINT32_MAX : s.events; r.v[4] = s.monitor_error;
            msg_send(ctl, &r);
            _exit(0);
        default:
            station_stop(&s);
            _exit(92);
        }
    }
}

/* =========================================================================================
 * Listener parent: one interface, a fixed peer, persists across bind generations, at most one
 * session per slot. Session children exec the installed inetd-mode sshd. */
struct listener { int ctl, server; const char *iface; struct in_addr peer; };

static int listener_bind(struct listener *l, uint32_t ip)
{
    if (l->server >= 0) close(l->server);
    l->server = -1;
    struct sockaddr_in local = {.sin_family = AF_INET, .sin_port = htons(2222)};
    local.sin_addr.s_addr = ip;
    int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    if (fd < 0) return errno;
    /* A retired LAN session can remain in TIME_WAIT when DHCP returns the same
     * address. Keep the exact address/device binding and one live listener. */
    if ((!strcmp(l->iface, "wlan0") &&
         setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &(int){1}, sizeof(int))) ||
        setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, l->iface, strlen(l->iface) + 1) ||
        setsockopt(fd, SOL_SOCKET, SO_DONTROUTE, &(int){1}, sizeof(int)) ||
        bind(fd, (void *)&local, sizeof(local)) || listen(fd, 1)) { int e = errno; close(fd); return e; }
    l->server = fd;
    return 0;
}

static void listener_drain(struct listener *l)
{
    if (l->server < 0) return;
    for (;;) {
        int c = accept4(l->server, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK);
        if (c < 0) break;
        close(c);
    }
}

static void listener_slot(struct listener *l, const struct m2_msg *m, struct m2_msg *r)
{
    uint64_t term = m->v[0], kill_at = m->v[1], end = m->v[2];
    uint32_t eligible = 0, wrong = 0, survivors = 0;
    int status = 0;
    pid_t session = -1;
    r->v[S_OPEN_MS] = (uint32_t)now_ms();
    while (session < 0 && l->server >= 0) {
        uint64_t now = now_ms();
        if (now >= term) break;
        struct pollfd p[2] = {{l->server, POLLIN, 0}, {station_pipe[0], POLLIN, 0}};
        int rc = poll(p, 2, (int)(term - now));
        if (p[1].revents || station_stopped()) break;
        if (rc <= 0) continue;
        struct sockaddr_in peer;
        socklen_t n = sizeof(peer);
        int c = accept4(l->server, (void *)&peer, &n, SOCK_CLOEXEC);
        if (c < 0) continue;
        if (n != sizeof(peer) || peer.sin_family != AF_INET || peer.sin_addr.s_addr != l->peer.s_addr) {
            wrong++; close(c); continue; /* wrong peers are refused before fork */
        }
        if (station_stopped()) { close(c); break; }
        session = fork();
        if (!session) {
            setpgid(0, 0);
            if (dup2(c, 0) < 0 || dup2(c, 1) < 0) _exit(126);
            int null = open("/dev/null", O_WRONLY | O_CLOEXEC);
            if (null < 0 || dup2(null, 2) < 0) _exit(126);
            if (syscall(SYS_close_range, 3, ~0U, 0)) _exit(126);
            char *const args[] = {"/usr/sbin/sshd", "-i", "-e", "-f", "/run/net/sshd_config", NULL};
            char *const env[] = {"PATH=/usr/sbin:/usr/bin", "LANG=C", NULL};
            execve(args[0], args, env);
            _exit(127);
        }
        close(c);
        if (session < 0) break;
        eligible = 1;
        setpgid(session, session);
    }
    if (session > 0) {
        if (wait_until(session, &status, term)) {
            kill(-session, SIGTERM);       /* the session's own process group */
            tree(getpid(), SIGTERM);       /* plus descendants that left it (setsid) */
            if (wait_until(session, &status, kill_at)) {
                kill(-session, SIGKILL);
                tree(getpid(), SIGKILL);
                if (wait_until(session, &status, end)) status = M2_WAIT_UNKNOWN;
            }
        }
        /* Reap the rest of the tree: this listener is the subreaper for orphaned descendants. */
        if (tree(getpid(), 0)) {
            tree(getpid(), SIGTERM);
            for (uint64_t t = now_ms() + 500; now_ms() < t && tree(getpid(), 0);) {
                int st; while (waitpid(-1, &st, WNOHANG) > 0) {}
                usleep(20000);
            }
            tree(getpid(), SIGKILL);
        }
        for (uint64_t t = now_ms() + 300; now_ms() < t;) {
            int st; if (waitpid(-1, &st, WNOHANG) <= 0) usleep(20000);
        }
        survivors = tree(getpid(), 0);
    }
    listener_drain(l);
    r->v[S_OPENED] = 1; r->v[S_ELIGIBLE] = eligible; r->v[S_WRONG] = wrong;
    r->v[S_WAIT] = (uint32_t)status; r->v[S_SURVIVORS] = survivors; r->v[S_CLOSE_MS] = (uint32_t)now_ms();
}

static int listener_main(int ctl, const char *iface, uint32_t peer)
{
    if (station_pipe[1] >= 0) { close(station_pipe[1]); station_pipe[1] = -1; }
    struct listener l = {.ctl = ctl, .server = -1, .iface = iface};
    l.peer.s_addr = peer;
    prctl(PR_SET_CHILD_SUBREAPER, 1);
    if (drop_caps(KEEP_LISTENER, KEEP_LISTENER)) _exit(90);
    for (;;) {
        struct m2_msg m, r;
        int e = msg_recv(ctl, &m, now_ms() + 3600000);
        if (e == ETIMEDOUT) continue;
        if (e) _exit(91);
        switch (m.type) {
        case 'B': r = make('R'); r.v[0] = listener_bind(&l, m.v[0]); msg_send(ctl, &r); break;
        case 'C': if (l.server >= 0) close(l.server); l.server = -1; r = make('C'); msg_send(ctl, &r); break;
        case 'S': r = make('S'); listener_slot(&l, &m, &r); msg_send(ctl, &r); break;
        case 'Z': if (l.server >= 0) close(l.server); r = make('Z'); msg_send(ctl, &r); _exit(0);
        default: _exit(92);
        }
    }
}

/* =========================================================================================
 * Owner: init of the private PID namespace. Sequences the experiment; publishes through the
 * observer; stops and reaps everything. */
struct child { pid_t pid; int ctl; int status; int reaped; };
struct owner {
    int obs;
    struct m2_msg admit;
    struct child station, usb, lan;
    struct capacity ready, peak, stop;
    int peak_set;
    uint32_t phases, terminal;
    struct m2_msg slots[3];
    int sshd_dir;
};

static void track(struct owner *o)
{
    struct capacity c;
    if (sample(&c)) return;
    if (!o->peak_set || c.bfree < o->peak.bfree) o->peak.bfree = c.bfree;
    if (!o->peak_set || c.ffree < o->peak.ffree) o->peak.ffree = c.ffree;
    o->peak.blocks = c.blocks; o->peak.files = c.files; o->peak.bsize = c.bsize;
    o->peak_set = 1;
}

static int start_child(struct child *c, int (*body)(int, const char *, uint32_t), const char *iface, uint32_t peer)
{
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair)) return errno;
    pid_t pid = fork();
    if (pid < 0) { int e = errno; close(pair[0]); close(pair[1]); return e; }
    if (!pid) {
        close(pair[0]);
        _exit(body(pair[1], iface, peer));
    }
    close(pair[1]);
    c->pid = pid; c->ctl = pair[0]; c->reaped = 0;
    return 0;
}

static int station_body(int ctl, const char *iface, uint32_t peer) { (void)iface; (void)peer; return station_main(ctl); }

/* Ask a child; a dead child (EOF) is reported as EPIPE. */
static int ask(struct child *c, struct m2_msg *m, struct m2_msg *r, uint64_t until)
{
    if (c->pid <= 0) return ECHILD;
    int e = msg_send(c->ctl, m);
    return e ? e : msg_recv(c->ctl, r, until);
}

static int checkpoint(struct owner *o, uint32_t phase, uint64_t until)
{
    struct m2_msg query = make('G'), reply;
    query.v[0] = phase;
    int err = ask(&o->station, &query, &reply, until);
    if (err) return err;
    if (reply.type == 'F' && reply.v[1]) return (int)reply.v[1];
    return reply.type == 'G' && !station_stopped() ? 0 : EPROTO;
}

static void reap(struct child *c, unsigned grace)
{
    if (c->pid <= 0 || c->reaped) return;
    if (c->ctl >= 0) {
        struct m2_msg z = make('Z'), r;
        if (!msg_send(c->ctl, &z)) msg_recv(c->ctl, &r, now_ms() + grace);
    }
    if (stop_child(c->pid, &c->status, grace)) c->status = M2_WAIT_UNKNOWN;
    c->reaped = 1;
    if (c->ctl >= 0) close(c->ctl);
    c->ctl = -1;
}

/* Send one phase to the observer; returns the published guest ms, or 0 if refused. */
static uint32_t publish(struct owner *o, struct m2_msg *p, uint64_t until)
{
    struct m2_msg r;
    track(o);
    struct capacity c;
    if (!sample(&c)) { p->v[P_BFREE] = c.bfree; p->v[P_FFREE] = c.ffree; p->v[P_BLOCKS] = c.blocks; p->v[P_FILES] = c.files; p->v[P_BSIZE] = c.bsize; }
    if (msg_send(o->obs, p) || msg_recv(o->obs, &r, until) || r.type != M2_ACK) return 0;
    o->phases++;
    return r.v[K_PUBLISHED_MS] ? r.v[K_PUBLISHED_MS] : 1;
}

static int terminal(struct owner *o, uint32_t phase, uint32_t status, uint32_t err)
{
    struct m2_msg p = make(M2_PHASE);
    p.v[P_PHASE] = phase; p.v[P_STATUS] = status; p.v[P_ERRNO] = err;
    o->terminal = status;
    LOG("terminal phase=%u status=%u errno=%u\n", phase, status, err);
    publish(o, &p, now_ms() + 3000);
    return (int)status;
}

/* Run one slot on a listener; record it with the observer. */
static int slot(struct owner *o, struct child *l, unsigned index, uint32_t published, uint32_t phase_end)
{
    struct m2_msg m = make('S'), r;
    uint64_t term = published + M2_SLOT_TERM_MS, kill_at = published + M2_SLOT_KILL_MS, end = published + M2_SLOT_END_MS;
    if (end > phase_end) { uint64_t cut = end - phase_end; term -= cut; kill_at -= cut; end = phase_end; }
    m.v[0] = (uint32_t)term; m.v[1] = (uint32_t)kill_at; m.v[2] = (uint32_t)end;
    int e = station_stopped() ? ECANCELED : ask(l, &m, &r, end + 1000);
    struct m2_msg s = make(M2_SLOT);
    s.v[S_INDEX] = index;
    if (!e && r.type == 'S') memcpy(&s.v[S_OPENED], &r.v[S_OPENED], sizeof(uint32_t) * 7);
    o->slots[index] = s;
    track(o);
    struct m2_msg k;
    if (msg_send(o->obs, &s) || msg_recv(o->obs, &k, now_ms() + 3000)) return EPROTO;
    LOG("slot %u eligible=%u wrong=%u wait=0x%x survivors=%u\n", index, s.v[S_ELIGIBLE], s.v[S_WRONG], s.v[S_WAIT], s.v[S_SURVIVORS]);
    return e;
}

struct probe_result { int32_t remount, sysfs, reboot, module, mknod, kill_observer, kill_recovery; };

#ifdef M2_WIRED_FIXTURE
static int probe_kill(pid_t pid)
{
    if (pid <= 1) return EINVAL;
    if (!kill(pid, 0)) return EEXIST;          /* that number names a process in this namespace */
    if (errno != ESRCH) return errno;
    return kill(pid, SIGKILL) ? errno : 0;     /* the observer's global PID: must not resolve */
}

static void probe(struct owner *o, struct probe_result *p)
{
    int pipefd[2];
    memset(p, 0, sizeof(*p));
    if (pipe2(pipefd, O_CLOEXEC)) return;
    pid_t pid = fork();
    if (!pid) {
        struct probe_result r;
        if (drop_caps(KEEP_OWNER, KEEP_OWNER)) _exit(90); /* a worker's capabilities */
        r.remount = mount(NULL, "/sys", NULL, MS_REMOUNT | MS_BIND, NULL) ? errno : 0;
        r.sysfs = mount("sysfs", "/sys", "sysfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) ? errno : 0;
        r.reboot = syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2, LINUX_REBOOT_CMD_CAD_OFF, NULL) ? errno : 0;
        r.module = syscall(SYS_init_module, NULL, 0, "") ? errno : 0;
        r.mknod = mknod("/run/m2-probe-node", S_IFCHR | 0600, makedev(1, 3)) ? errno : 0;
        if (!r.mknod) unlink("/run/m2-probe-node");
        r.kill_observer = probe_kill((pid_t)o->admit.v[A_OBSERVER_PID]);
        r.kill_recovery = probe_kill((pid_t)o->admit.v[A_RECOVERY_PID]);
        (void)!write(pipefd[1], &r, sizeof(r));
        _exit(0);
    }
    close(pipefd[1]);
    if (pid > 0) {
        if (read(pipefd[0], p, sizeof(*p)) != sizeof(*p)) memset(p, 0xff, sizeof(*p));
        int st; waitpid(pid, &st, 0);
    }
    close(pipefd[0]);
}

#endif

static int share_stop_watch(int obs)
{
    struct m2_msg watch = make(M2_WATCH), ack;
    int error = msg_send(obs, &watch);
    if (error) return error;
    char token = 'W';
    struct iovec io = {&token, 1};
    union { struct cmsghdr align; char bytes[CMSG_SPACE(sizeof(int))]; } control = {0};
    struct msghdr msg = {.msg_iov = &io, .msg_iovlen = 1, .msg_control = control.bytes,
                         .msg_controllen = sizeof(control.bytes)};
    struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
    c->cmsg_level = SOL_SOCKET; c->cmsg_type = SCM_RIGHTS; c->cmsg_len = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(c), &station_pipe[0], sizeof(int));
    if (sendmsg(obs, &msg, MSG_NOSIGNAL) != 1) return EIO;
    error = msg_recv(obs, &ack, now_ms() + 2000);
    return error ? error : ack.type == M2_ACK ? 0 : EPROTO;
}

static int owner_main(int obs, const struct m2_msg *admit, int go)
{
    struct owner o;
    memset(&o, 0, sizeof(o));
    o.obs = obs; o.admit = *admit;
    o.station.ctl = o.usb.ctl = o.lan.ctl = -1;
    o.station.status = o.usb.status = o.lan.status = M2_NOT_STARTED;
    char byte;
    struct pollfd gp = {go, POLLIN, 0};
    if (poll(&gp, 1, 5000) != 1 || read(go, &byte, 1) != 1) _exit(80);
    close(go);
    signal(SIGPIPE, SIG_IGN);
    struct statvfs proc_flags;
    struct stat self, init;
    const unsigned long proc_required = ST_RDONLY | ST_NOSUID | ST_NODEV | ST_NOEXEC;
    if (getpid() != 1 || mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL) ||
        mount("proc", "/proc", "proc", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) ||
        statvfs("/proc", &proc_flags) || (proc_flags.f_flag & proc_required) != proc_required ||
        stat("/proc/self", &self) || stat("/proc/1", &init) ||
        self.st_dev != init.st_dev || self.st_ino != init.st_ino) _exit(81);
    if (drop_caps(KEEP_OWNER, KEEP_OWNER | C(CAP_SETPCAP)) || pipe2(station_pipe, O_CLOEXEC | O_NONBLOCK) ||
        share_stop_watch(obs)) _exit(82);
    struct m2_msg stopped = make(M2_STOPPED);
#ifdef M2_WIRED_FIXTURE
    struct probe_result pr;
#endif
    int status = M2_OK, err = 0;
    uint32_t phase = M2_BASELINE_READY;
    struct m2_msg r, m;
    uint32_t usb_ip = admit->v[A_USB_LOCAL];
    uint32_t published;

    /* Runtime capacity: refuse to start into an exhausted /run; remove whatever a failed start made. */
    struct capacity c0;
    if ((err = sample(&c0))) { status = M2_OBSERVER_MISMATCH; goto out; }
    o.ready = c0; track(&o);
    if (c0.ffree < 16 || c0.bfree < 4) { status = M2_RUN_EXHAUSTED; err = ENOSPC; goto out; }
    if (mkdir("/run/sshd", 0700)) { err = errno; status = err == ENOSPC ? M2_RUN_EXHAUSTED : M2_OBSERVER_MISMATCH; goto out; }
    o.sshd_dir = 1;
    if (admit->v[A_MODULE_ERRNO]) { status = M2_STATION_FAILED; err = (int)admit->v[A_MODULE_ERRNO]; goto out; }
    if (!admit->v[A_USB_ERRNO]) {
        const char *usb_if = vm ? "eth0" : "usb0";
        if ((err = start_child(&o.usb, (int (*)(int, const char *, uint32_t))listener_main, usb_if, admit->v[A_USB_PEER]))) {
            status = M2_LISTENER_FAILED; goto out;
        }
        m = make('B'); m.v[0] = usb_ip;
        if ((err = ask(&o.usb, &m, &r, now_ms() + 3000)) || (err = (int)r.v[0])) { status = M2_LISTENER_FAILED; goto out; }
    }
    if ((err = start_child(&o.station, station_body, NULL, 0))) { status = M2_STATION_FAILED; goto out; }
    close(station_pipe[1]); station_pipe[1] = -1;
    m = make('B');
    if ((err = ask(&o.station, &m, &r, M2_ADMIT_MS - 2000))) { status = err == EPIPE ? M2_WORKER_DIED : M2_STATION_FAILED; goto out; }
    if (r.type != 'L') { status = (int)r.v[0]; err = (int)r.v[1]; goto out; }
    struct m2_msg lease1 = r;
    struct in_addr lan_peer;
    inet_pton(AF_INET, G0Q_LAN_PEER, &lan_peer);
    if ((err = start_child(&o.lan, (int (*)(int, const char *, uint32_t))listener_main, "wlan0", lan_peer.s_addr))) {
        status = M2_LISTENER_FAILED; goto out;
    }
    m = make('B'); m.v[0] = lease1.v[3];
    if ((err = ask(&o.lan, &m, &r, now_ms() + 3000)) || (err = (int)r.v[0])) { status = M2_LISTENER_FAILED; goto out; }
    sample(&o.ready);
    if (now_ms() >= M2_ADMIT_MS) { status = M2_PHASE_LATE; err = ETIMEDOUT; goto out; }
    struct m2_msg p = make(M2_PHASE);
    p.v[P_PHASE] = M2_BASELINE_READY; p.v[P_GEN] = 1;
    p.v[P_IP] = lease1.v[3]; p.v[P_GW] = lease1.v[4]; p.v[P_MASK] = lease1.v[5]; p.v[P_ASSOC_EVENTS] = lease1.v[6];
    p.v[P_CARRIER] = carrier_obs("wlan0"); p.v[P_USB_LISTENING] = !admit->v[A_USB_ERRNO]; p.v[P_LAN_LISTENING] = 1;
    if ((err = checkpoint(&o, M2_BASELINE_READY, M2_ADMIT_MS))) { status = M2_OBSERVER_MISMATCH; goto out; }
    if (!(published = publish(&o, &p, M2_ADMIT_MS))) { status = M2_OBSERVER_MISMATCH; err = EPROTO; o.terminal = status; goto stop; }
#ifdef M2_WIRED_FIXTURE
    if (is_case("probe")) probe(&o, &pr);
#endif

    /* LAN-1 */
    phase = M2_DOWN;
    if ((err = slot(&o, &o.lan, 0, published, M2_LAN1_MS))) { status = err == EPIPE ? M2_WORKER_DIED : M2_LISTENER_FAILED; goto out; }

    /* One planned outage. Close the gen-1 LAN listener first, then retire the lease and drop the link. */
    m = make('C');
    if ((err = ask(&o.lan, &m, &r, now_ms() + 3000))) { status = M2_WORKER_DIED; goto out; }
    m = make('O');
    err = ask(&o.station, &m, &r, M2_DOWN_MS - 1000);
    if (err) { status = err == EPIPE ? M2_WORKER_DIED : M2_PHASE_LATE; goto out; }
    if (r.type != 'W') { status = (int)r.v[0]; err = (int)r.v[1]; goto out; }
    p = make(M2_PHASE);
    p.v[P_PHASE] = M2_DOWN; p.v[P_GEN] = 1; p.v[P_OLD_IP] = lease1.v[3]; p.v[P_CARRIER] = r.v[2];
    p.v[P_ASSOC_EVENTS] = r.v[4]; p.v[P_USB_LISTENING] = !admit->v[A_USB_ERRNO];
    if ((err = checkpoint(&o, M2_DOWN, M2_DOWN_MS))) { status = M2_OBSERVER_MISMATCH; goto out; }
    if (!(published = publish(&o, &p, M2_DOWN_MS))) { status = M2_OBSERVER_MISMATCH; err = EPROTO; o.terminal = status; goto stop; }

    /* USB during the outage. The station keeps sampling carrier/association meanwhile. */
    phase = M2_REBOUND;
    if (o.usb.pid > 0) {
        if ((err = slot(&o, &o.usb, 1, published, M2_USB_MS))) { status = err == EPIPE ? M2_WORKER_DIED : M2_LISTENER_FAILED; goto out; }
        reap(&o.usb, 2000);
    }
    m = make('R');
    err = ask(&o.station, &m, &r, M2_LEASE2_MS);
    if (err) { status = err == EPIPE ? M2_WORKER_DIED : M2_PHASE_LATE; goto out; }
    if (r.type != 'L') { status = (int)r.v[0]; err = (int)r.v[1]; goto out; }
    struct m2_msg lease2 = r;
    m = make('B'); m.v[0] = lease2.v[3];
    if ((err = ask(&o.lan, &m, &r, now_ms() + 3000)) || (err = (int)r.v[0])) { status = M2_LISTENER_FAILED; goto out; }
    if (now_ms() >= M2_LEASE2_MS) { status = M2_PHASE_LATE; err = ETIMEDOUT; goto out; }
    p = make(M2_PHASE);
    p.v[P_PHASE] = M2_REBOUND; p.v[P_GEN] = 2; p.v[P_IP] = lease2.v[3]; p.v[P_GW] = lease2.v[4]; p.v[P_MASK] = lease2.v[5];
    p.v[P_REASSOC_MS] = lease2.v[9];
    p.v[P_ASSOC_EVENTS] = lease2.v[6]; p.v[P_DOWN_SAMPLES] = lease2.v[7]; p.v[P_OLD_IP] = lease1.v[3];
    p.v[P_CARRIER] = carrier_obs("wlan0"); p.v[P_LAN_LISTENING] = 1;
    if ((err = checkpoint(&o, M2_REBOUND, M2_LEASE2_MS))) { status = M2_OBSERVER_MISMATCH; goto out; }
#ifdef M2_WIRED_FIXTURE
    if (is_case("loss-after-checkpoint")) {
        struct m2_msg inject = make('J'), confirmed;
        err = ask(&o.station, &inject, &confirmed, now_ms() + 2000);
        if (err || confirmed.type != 'J' || confirmed.v[0] != ENOTCONN || !station_stopped()) {
            err = EPROTO; status = M2_OBSERVER_MISMATCH; goto out;
        }
        LOG("fixture detected monitor loss after the owner checkpoint\n");
    }
#endif
    if (!(published = publish(&o, &p, M2_LEASE2_MS))) { status = M2_OBSERVER_MISMATCH; err = EPROTO; o.terminal = status; goto stop; }
    if ((err = slot(&o, &o.lan, 2, published, M2_LAN2_MS))) o.terminal = err == EPIPE ? M2_WORKER_DIED : M2_LISTENER_FAILED;
    goto stop;
out:
    terminal(&o, phase, (uint32_t)status, (uint32_t)err);
stop:
    /* Stop accepting, stop DHCP and the supplicant, reap sessions and workers. */
    reap(&o.lan, 2000);
    reap(&o.usb, 2000);
    struct m2_msg zr;
    memset(&zr, 0, sizeof(zr));
    zr.v[0] = zr.v[1] = zr.v[2] = M2_NOT_STARTED;
    if (o.station.pid > 0 && !o.station.reaped) {
        struct m2_msg z = make('Z');
        if (msg_send(o.station.ctl, &z) || msg_recv(o.station.ctl, &zr, now_ms() + 6000) || zr.type != 'Z') {
            zr.v[0] = zr.v[1] = zr.v[2] = M2_WAIT_UNKNOWN;
            zr.v[3] = UINT32_MAX; zr.v[4] = ENODATA;
        }
        if (stop_child(o.station.pid, &o.station.status, 2000)) o.station.status = M2_WAIT_UNKNOWN;
        o.station.reaped = 1;
    }
    /* Anything else left in this namespace is an orphan of a dead worker; it is ours to end. */
    unsigned orphans = tree(1, 0);
    if (orphans) {
        tree(1, SIGTERM);
        for (uint64_t t = now_ms() + 1000; now_ms() < t && tree(1, 0);) { int st; while (waitpid(-1, &st, WNOHANG) > 0) {} usleep(20000); }
        tree(1, SIGKILL);
    }
    for (uint64_t t = now_ms() + 500; now_ms() < t;) { int st; if (waitpid(-1, &st, WNOHANG) <= 0) usleep(20000); }
    unsigned survivors = tree(1, 0);
    /* Remove the runtime objects this start created (successful or not). */
    rmdir("/run/wpa_supplicant");
    if (o.sshd_dir) rmdir("/run/sshd");
    track(&o);
    sample(&o.stop);
    stopped.v[T_STATUS] = o.terminal; stopped.v[T_ERRNO] = (uint32_t)err;
    stopped.v[T_STATION] = (uint32_t)o.station.status; stopped.v[T_SUPPLICANT] = zr.v[0];
    stopped.v[T_DHCP1] = zr.v[1]; stopped.v[T_DHCP2] = zr.v[2];
    stopped.v[T_USB_LISTENER] = (uint32_t)o.usb.status; stopped.v[T_LAN_LISTENER] = (uint32_t)o.lan.status;
    stopped.v[T_ASSOC_TOTAL] = zr.v[3];
    stopped.v[T_MONITOR_ERRNO] = zr.v[4];
#ifdef M2_WIRED_FIXTURE
    if (is_case("extra-association-record")) stopped.v[T_ASSOC_TOTAL]++;
#endif
    stopped.v[T_SURVIVORS] = survivors; stopped.v[T_ORPHANS] = orphans;
    stopped.v[T_READY_BFREE] = o.ready.bfree; stopped.v[T_READY_FFREE] = o.ready.ffree;
    stopped.v[T_PEAK_BFREE] = o.peak.bfree; stopped.v[T_PEAK_FFREE] = o.peak.ffree;
    stopped.v[T_STOP_BFREE] = o.stop.bfree; stopped.v[T_STOP_FFREE] = o.stop.ffree;
    stopped.v[T_BLOCKS] = o.stop.blocks; stopped.v[T_FILES] = o.stop.files; stopped.v[T_BSIZE] = o.stop.bsize;
#ifdef M2_WIRED_FIXTURE
    if (is_case("probe")) {
        stopped.v[T_PROBE_RAN] = 1;
        stopped.v[T_PROBE_REMOUNT] = pr.remount; stopped.v[T_PROBE_SYSFS] = pr.sysfs; stopped.v[T_PROBE_REBOOT] = pr.reboot;
        stopped.v[T_PROBE_MODULE] = pr.module; stopped.v[T_PROBE_MKNOD] = pr.mknod;
        stopped.v[T_PROBE_KILL_OBSERVER] = pr.kill_observer; stopped.v[T_PROBE_KILL_RECOVERY] = pr.kill_recovery;
    }
#endif
    LOG("stopped status=%u survivors=%u orphans=%u at=%llu\n", o.terminal, survivors, orphans, (unsigned long long)now_ms());
    msg_send(obs, &stopped);
    msg_recv(obs, &r, now_ms() + 3000);
    return 0;
}

/* =========================================================================================
 * Supervisor: started once by installed SysVinit. Admission first, service work after. */
int main(void)
{
    if (getpid() == 1 || getppid() != 1 || geteuid() || getuid()) return 10;
    signal(SIGPIPE, SIG_IGN);
#ifdef M2_WIRED_FIXTURE
    if (access("/run/net/virtio-model", F_OK)) return 10;
    if (read_line("/run/net/vm-case", vm_case, sizeof(vm_case))) vm_case[0] = 0;
#endif
    struct sockaddr_un address;
    socklen_t size = m2_address(&address);
    int fd = -1;
    while (now_ms() < M2_ADMIT_MS) {
        fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
        if (fd < 0) return 11;
        if (!connect(fd, (void *)&address, size)) break;
        close(fd); fd = -1;
        usleep(100000);
    }
    if (fd < 0) return 12;
    struct m2_msg hello = make(M2_HELLO), admit;
    hello.v[H_PID] = (uint32_t)getpid(); hello.v[H_VERSION] = 1;
    if (msg_send(fd, &hello) || msg_recv(fd, &admit, M2_ADMIT_MS) || admit.type != M2_ADMIT) return 13;
    if (vm) { /* VM-only diagnostics: the observer's serial line (console=tty0 hides /dev/console) */
        char tty[64];
        snprintf(tty, sizeof(tty), "/proc/%u/root/dev/ttyAMA0", admit.v[A_OBSERVER_PID]);
        int k = open(tty, O_WRONLY | O_NOCTTY | O_CLOEXEC);
        if (k >= 0) { dup2(k, 2); close(k); }
    }
    LOG("admitted at=%llu module=%u usb=%u\n", (unsigned long long)now_ms(), admit.v[A_MODULE_ERRNO], admit.v[A_USB_ERRNO]);
    if (prctl(PR_SET_CHILD_SUBREAPER, 1)) return 14;
    int go[2];
    if (pipe2(go, O_CLOEXEC)) return 15;
    int owner_fd = -1;
    pid_t owner = (pid_t)syscall(SYS_clone, CLONE_NEWPID | CLONE_NEWNS | CLONE_PIDFD | SIGCHLD,
                                 NULL, &owner_fd, NULL, NULL);
    if (owner < 0) return 16;
    if (!owner) {
        close(go[1]);
        _exit(owner_main(fd, &admit, go[0]));
    }
    close(go[0]);
    /* The namespace child cannot start services until the outer supervisor
     * has dropped capabilities and can only signal this particular child. */
    if (owner_fd < 0 || drop_caps(0, 0) || confine_supervisor(fd, go[1], owner_fd)) {
        close(go[1]);
        return 16;
    }
    struct m2_msg o = make(M2_OWNER);
    o.v[O_OWNER_PID] = (uint32_t)owner;
    if (msg_send(fd, &o) || write(go[1], "g", 1) != 1) {
        close(go[1]);
        return 17;
    }
    close(go[1]);
    int status = 0;
    if (wait_until(owner, &status, M2_DONE_MS - 2000)) {
        if (syscall(SYS_pidfd_send_signal, owner_fd, SIGKILL, NULL, 0) ||
            wait_until(owner, &status, M2_DONE_MS)) return 18;
    }
    int st;
    while (waitpid(-1, &st, WNOHANG) > 0) {}
    struct m2_msg done = make(M2_DONE);
    done.v[D_OWNER_WAIT] = (uint32_t)status; done.v[D_OWNER_PID] = (uint32_t)owner;
    msg_send(fd, &done);
    LOG("done owner=0x%x at=%llu\n", (unsigned)status, (unsigned long long)now_ms());
    return 0;
}

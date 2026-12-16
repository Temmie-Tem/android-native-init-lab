/* Restricted to V2 virt initramfs, no device payload or board backend. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <net/if.h>
#include <poll.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/random.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include "meter.h"

/* libcrypto.so.3 from the same ARM64 VM userspace as sshd. */
typedef struct evp_md_st EVP_MD;
extern const EVP_MD *EVP_sha256(void);
extern unsigned char *HMAC(const EVP_MD *, const void *, int,
                           const unsigned char *, size_t, unsigned char *, unsigned int *);
extern int CRYPTO_memcmp(const void *, const void *, size_t);

static char fault[24], usb[16], wlan[16];
static unsigned scale, duration, start;
static unsigned char key[32], boot[16];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct sample ring[SLOTS];
static unsigned head;
static int ready;
static pid_t sshd;
static int is(const char *name) { return !strcmp(fault, name); }
static void check(int ok, const char *stage)
{
    if (!ok) {
        dprintf(2, "FAIL %s %d\n", stage, errno);
        _exit(1);
    }
}

static void nic(const char *name, const char *address)
{
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct ifreq r = {0};
    struct sockaddr_in a = {.sin_family=AF_INET};
    snprintf(r.ifr_name, IFNAMSIZ, "%s", name);
    if (address) {
        check(inet_pton(AF_INET, address, &a.sin_addr) == 1, "address");
        memcpy(&r.ifr_addr, &a, sizeof a);
        check(!ioctl(fd, SIOCSIFADDR, &r), name);
        a.sin_addr.s_addr = htonl(0xffffff00);
        memcpy(&r.ifr_netmask, &a, sizeof a);
        check(!ioctl(fd, SIOCSIFNETMASK, &r), "mask");
    }
    r.ifr_flags = address ? IFF_UP : 0;
    check(!ioctl(fd, SIOCSIFFLAGS, &r), "flags");
    close(fd);
}

static const char *usb_dev, *wifi_dev;

static void interfaces(void)
{
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    const char *dev[] = {"eth0", "eth1"};
    for (int i=0; i<2; i++) {
        struct ifreq r = {0};
        snprintf(r.ifr_name, IFNAMSIZ, "%s", dev[i]);
        check(!ioctl(fd, SIOCGIFHWADDR, &r), "virtual NIC");
        if (r.ifr_hwaddr.sa_data[5] == 1) usb_dev = dev[i];
        if (r.ifr_hwaddr.sa_data[5] == 2) wifi_dev = dev[i];
    }
    close(fd);
    check(usb_dev && wifi_dev, "ambiguous NIC");
}

static int server(const char *name, const char *address)
{
    int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    struct sockaddr_in a = {.sin_family=AF_INET, .sin_port=htons(8080)};
    check(fd >= 0 && !setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, name, strlen(name)+1)
          && inet_pton(AF_INET, address, &a.sin_addr) == 1
          && !bind(fd, (struct sockaddr *)&a, sizeof a) && !listen(fd, 4), "listen");
    return fd;
}

static void sign_bytes(const void *data, size_t n, unsigned char *mac)
{
    unsigned int len;
    check(HMAC(EVP_sha256(), key, 32, data, n, mac, &len) && len == 32, "HMAC");
}

struct header { char version[4]; unsigned char id[16]; uint32_t seq, now, stop; };
_Static_assert(sizeof(struct header) == 32, "header");
enum { TOKEN = 43, PREFIX = 5, REQUEST = PREFIX + TOKEN + 1 + 64 + 13 };

static int respond(int fd, int path)
{
    /* Fixed length, no unbounded framing or request-dependent allocation. */
    char req[REQUEST+1] = {0}, hex[65];
    unsigned char mac[32], buf[TOKEN + sizeof(struct header) + sizeof ring + 32];
    struct timeval limit = {1,0};
    check(!setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &limit, sizeof limit) &&
          !setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof limit), "timeout");
    if (recv(fd, req, REQUEST, MSG_WAITALL) != REQUEST || memcmp(req, "GET /", PREFIX)
        || strcmp(req+REQUEST-13, " HTTP/1.0\r\n\r\n")) return 0;
    char *token = req + PREFIX, op = token[0];
    if (path == 0 ? (op != 'U' && op != 'A') : (op != 'W' && op != 'H')) return 0;
    if ((ready && op == 'A') || (!ready && op != 'A' && op != 'U')) return 0;
    sign_bytes(token, TOKEN, mac);
    for (unsigned i=0; i<32; i++) snprintf(hex+i*2, 3, "%02x", mac[i]);
    if (CRYPTO_memcmp(hex, token+TOKEN+1, 64)) return 0;
    unsigned cursor;
    if (sscanf(token+1, "/%8x/", &cursor) != 1) return 0;
    struct header h = {0};
    memcpy(h.version, "SK02", 4);
    memcpy(h.id, boot, 16);
    memcpy(buf, token, TOKEN);
    size_t n = TOKEN + sizeof h;
    pthread_mutex_lock(&lock);
    h.seq = head;
    h.now = ready ? (clock_ms()-start)*scale : 0;
    if (head) h.stop = ring[(head-1)%SLOTS].reason;
    if (op == 'U' || op == 'W') {
        if (is("stale") && head > 5) h.seq = cursor;
        unsigned first = h.seq > SLOTS ? h.seq - SLOTS : 0;
        if (cursor > first) first = cursor;
        for (unsigned i=first; i<h.seq; i++) {
            memcpy(buf+n, &ring[i%SLOTS], sizeof(struct sample));
            n += sizeof(struct sample);
        }
    }
    pthread_mutex_unlock(&lock);
    memcpy(buf+TOKEN, &h, sizeof h);
    sign_bytes(buf, n, buf+n);
    n += 32;
    char line[100];
    int bytes = snprintf(line, sizeof line, "HTTP/1.0 200 OK\r\nContent-Length: %zu\r\n\r\n", n-TOKEN);
    if (send(fd, line, bytes, MSG_NOSIGNAL) != bytes) return 0;
    for (size_t i=TOKEN; i<n;) {
        ssize_t sent = send(fd, buf+i, n-i, MSG_NOSIGNAL);
        if (sent <= 0) return 0;
        i += sent;
    }
    return op == 'A';
}

/* VM-only sensor and event source. kmsg, supplicant, lease callbacks and
 * the watchdog owner all feed the same accumulator, independently of pulls. */
static void fixture(struct meter *m, unsigned t)
{
    struct sample *s = &m->current;
    static const uint32_t binding[] = {1, 2, 3, 4};
    uint32_t zones[ZONES];
    for (unsigned i=0; i<ZONES; i++) zones[i] = 38000 + i*100;
    power(m, is("thermal") && t >= 120 ? 45000 : 31000, 30000, 100, 12000, 2, zones);
    if (!t) {
        radio(m, "Connected to fixture\n signal: -53 dBm\n tx bitrate: 72.0 MBit/s\n");
        message(m, "CTRL-EVENT-CONNECTED");
        lease(m, t, is("dhcp") ? 120 : 7200, binding, 0);
    }
    if (t && !(t % 3600)) {
        lease(m, t, 7200, binding, 1);
        message(m, "WPA: Group rekeying completed");
    }
    if (t == 60 && is("dhcp")) s->dhcp_fail++; /* no ACK, expiry fence still active */
    if (t == 120) {
        if (is("wifi")) {
            message(m, "CTRL-EVENT-DISCONNECTED");
            radio(m, "Not connected.");
        }
        if (is("rekey")) message(m, "WPA: Group Key Handshake failed");
        if (is("firmware")) message(m, "3,2,0,-;brcmfmac: firmware timeout");
    }
    if (!t) s->kick_ok = 1; /* arm, no keepalive yet */
    else if (!is("reset") || t < 90) watchdog(m, t, 1, 1);
    else s->kick_ok = 0; /* freeze owner, independent timeout still runs */
}

static void *sampler(void *unused)
{
    (void)unused;
    struct meter m = {0};
    for (unsigned t=0; t<=duration; t+=5) {
        uint32_t at = start + t*1000u/scale;
        struct timespec ts = {at/1000, (at%1000)*1000000L};
        int err;
        do err = clock_nanosleep(CLOCK_BOOTTIME, TIMER_ABSTIME, &ts, NULL); while (err == EINTR);
        check(!err, "timer");
        fixture(&m, t);
        if (is("reset") && t - m.last_kick >= 32) {
            dprintf(2, "VM_WATCHDOG_TIMEOUT %u %u\n", m.last_kick, t);
            reboot(RB_AUTOBOOT); /* PID 1 in the disposable virt VM only */
            check(0, "VM reset");
        }
        if (t % 30) continue;
        struct sample s;
        snapshot(&m, (clock_ms()-start)*scale, &s);
        pthread_mutex_lock(&lock);
        ring[head++ % SLOTS] = s;
        pthread_mutex_unlock(&lock);
        if (t == 120 && is("usb")) nic(usb_dev, NULL);
        if (t == 120 && (is("wifi") || is("both") || is("dhcp") ||
                         is("firmware") || is("rekey"))) {
            nic(wifi_dev, NULL);
            if (is("both")) nic(usb_dev, NULL);
        }
        if ((s.reason && !is("reset")) || t == duration) {
            dprintf(2, "VM_END %u %u %u %u\n", s.seq, s.elapsed_ms, s.boot_ms, s.reason);
            break;
        }
    }
    return NULL;
}

static int observe(void)
{
#include "listener.inc"
    interfaces();
    nic(usb_dev, usb);
    struct pollfd fds[2] = {{server(usb_dev, usb), POLLIN, 0}, {-1, POLLIN, 0}};
    dprintf(2, "VM_USB_READY\n");
    while (1) {
        int n = poll(fds, 2, 1000);
        if (n < 0 && errno == EINTR) continue;
        check(n >= 0, "poll");
        for (int i=0; i<2; i++) {
            if (!(fds[i].revents & POLLIN)) continue;
            int fd = accept4(fds[i].fd, NULL, NULL, SOCK_CLOEXEC);
            if (fd < 0) continue;
            int permit = respond(fd, i);
            close(fd);
            if (!permit) continue;
            check(!access("/network/fw/soak.fixture", R_OK), "firmware");
            nic(wifi_dev, wlan);
            fds[1].fd = server(wifi_dev, wlan);
            sshd = fork();
            if (!sshd) {
                execl("/usr/sbin/sshd", "/usr/sbin/sshd", "-D", "-e", "-f", "/config", (char *)NULL);
                _exit(90);
            }
            check(sshd > 0, "sshd");
            /* Do not add a synthetic warm-up connection to the WLAN trace. */
            for (int j=0; j<200 && access("/run/sshd.pid", F_OK); j++) usleep(10000);
            check(!access("/run/sshd.pid", F_OK), "ssh startup");
            ready = 1;
            start = clock_ms();
            pthread_t worker;
            check(!pthread_create(&worker, NULL, sampler, NULL), "sampler");
            dprintf(2, "VM_STATION_READY\n");
        }
    }
}

int main(void)
{
    if (getpid() != 1 || access("/soak-virt", F_OK)) return 1;
    int fd = open("/serial", O_WRONLY);
    if (fd < 0 || dup2(fd, 2) < 0) return 1;
    check(!mount("proc", "/proc", "proc", MS_NOSUID|MS_NOEXEC, NULL) &&
          !mount("sysfs", "/sys", "sysfs", MS_NOSUID|MS_NOEXEC, NULL) &&
          !mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID|MS_NOEXEC, NULL), "mounts");
    check(!access("/network/fw/soak.fixture", R_OK), "initial firmware");
    FILE *f = fopen("/study", "rb");
    check(f && fread(key, 1, sizeof key, f) == sizeof key &&
          fscanf(f, "%23s %u %u %15s %15s", fault, &scale, &duration, usb, wlan) == 5 &&
          scale && scale <= 60 && duration && duration <= 43200, "profile");
    fclose(f);
    check(getrandom(boot, sizeof boot, 0) == sizeof boot, "boot");
    pid_t child = fork();
    if (!child) _exit(observe());
    int status;
    check(child > 0 && waitpid(child, &status, 0) == child, "observer");
    dprintf(2, "FAIL child %d\n", status);
    return 1;
}

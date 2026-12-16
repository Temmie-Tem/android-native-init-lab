/* QEMU PID 1 only. No physical UDC binding, real firmware, service or permit. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <net/if.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#ifndef BACKUP_VM
#error Only the isolated virtio fixtures are supported
#endif

#define CHECK(x) do { if (!(x)) { dprintf(2, "LAB_ERROR %d %d\n", __LINE__, errno); _exit(71); } } while (0)

static uint64_t now_ms(void) {
    struct timespec t;
    CHECK(!clock_gettime(CLOCK_BOOTTIME, &t));
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

#include "s22plus_fyg8_max77705_result_parser.inc.c"
static unsigned char apt_key[32];
/* Selected functions from the hash-checked VM build. No station_ready or apt_call. */
#include "fixture.inc"

static char scenario[32];
static int mode(const char *s) { return !strcmp(scenario, s); }
static void event(const char *s) {
    dprintf(2, "LAB_EVENT %s %llu\n", s, (unsigned long long)now_ms());
}
static void isolate(void) {
    CHECK(!unshare(CLONE_NEWNS));
    CHECK(!mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL));
}
static void packet(char role, unsigned char buf[77]) {
    memcpy(buf, "H0-VIRT-", 8);
    buf[8] = role;
    int fd = open("/proc/sys/kernel/random/boot_id", O_RDONLY | O_CLOEXEC);
    CHECK(fd >= 0 && read(fd, buf+9, 36) == 36 && !close(fd));
    apt_mac(buf, 45, buf+45);
}
static int channel(int type, const char *dev) {
    int fd = socket(AF_INET, type | SOCK_CLOEXEC, 0);
    CHECK(fd >= 0 && !setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, dev, strlen(dev)+1));
    return fd;
}

static void usb(int notify) {
    event("usb_start");
    isolate();
    CHECK(!mount("configfs", "/config", "configfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL));
    CHECK(!mkdir("/config/usb_gadget/lab", 0700));
    CHECK(!chdir("/config/usb_gadget/lab"));
    CHECK(!mkdir("configs/c.1", 0700) && !mkdir("functions/ncm.usb0", 0700));
    CHECK(!symlink("functions/ncm.usb0", "configs/c.1/ncm.usb0"));
    CHECK(!access("UDC", F_OK));
    event("config_linked");
    CHECK(write(notify, "L", 1) == 1 && !close(notify));
    if (mode("usb_crash")) raise(SIGKILL);
    if (mode("usb_stall")) for (;;) pause();
    if (!if_nametoindex("usb0")) {
        event("usb_missing");
        _exit(40);
    }
    if (mode("wifi_first") || mode("staged")) sleep(5);
    child("/usb-up", NULL);
    int s = channel(SOCK_STREAM, "usb0");
    struct sockaddr_in local = {.sin_family=AF_INET, .sin_port=htons(24001)};
    CHECK(inet_pton(AF_INET, "172.31.246.2", &local.sin_addr) == 1);
    CHECK(!bind(s, (struct sockaddr *)&local, sizeof(local)) && !listen(s, 1));
    struct pollfd p = {s, POLLIN, 0};
    CHECK(poll(&p, 1, 5000) == 1);
    int c = accept4(s, NULL, NULL, SOCK_CLOEXEC);
    unsigned char buf[77];
    packet('U', buf);
    CHECK(c >= 0 && send(c, buf, sizeof buf, MSG_NOSIGNAL) == sizeof buf);
    CHECK(!close(c) && !close(s));
    event("usb_sent");
    _exit(0);
}

static void wifi(int fd) {
    event("wifi_start");
    isolate();
    CHECK(dup2(fd, 7) == 7);
    if (fd == 7) CHECK(fcntl(7, F_SETFD, 0) == 0);
    CHECK(!close_range(3, 6, 0) && !close_range(8, ~0U, 0));
    if (mode("wifi_crash")) raise(SIGKILL);
    if (mode("usb_first")) sleep(1);
    mark('+');
    board_station();
    CHECK(!address_matches("192.168.73.51"));
    int s = channel(SOCK_DGRAM, "wlan0");
    struct sockaddr_in dst = {.sin_family=AF_INET, .sin_port=htons(24002)};
    CHECK(inet_pton(AF_INET, "192.168.73.1", &dst.sin_addr) == 1);
    unsigned char buf[77];
    packet('W', buf);
    CHECK(sendto(s, buf, sizeof buf, 0, (struct sockaddr *)&dst, sizeof dst) == sizeof buf);
    CHECK(!close(s));
    event("wifi_sent");
    _exit(0);
}

static int reap(pid_t *pid, const char *name) {
    int st;
    pid_t r = waitpid(*pid, &st, WNOHANG);
    if (!r) return -1;
    CHECK(r == *pid);
    *pid = 0;
    int code = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
    dprintf(2, "LAB_EXIT %s %d\n", name, code);
    return code;
}

/* An ACK here only paces the unmodified VM station scripts. No connection to
 * the service protocol or host. A missing ACK is a separate failure case. */
static void experiment(void) {
    int a[2];
    int notice[2];
    CHECK(!pipe2(notice, O_NONBLOCK | O_CLOEXEC));
    pid_t u = fork();
    CHECK(u >= 0);
    if (!u) {
        close(notice[0]);
        usb(notice[1]);
    }
    close(notice[1]);
    int staged = mode("staged") || mode("staged_absent");
    int linked = 0;
    pid_t w = 0;
    int serial = mode("serial") || mode("serial_absent");
    int us = -1, launched = 0, channel_fd = -1, expired = 0;
    const char *order = "+0A1B2C3D4E5F6Gwrapdoligh";
    size_t n = 0;
    uint64_t end = now_ms() + ((mode("no_dhcp") || mode("neither")) ? 20000 : mode("usb_stall") ? 6500 : 13000);
    while (1) {
        if (u) us = reap(&u, "usb");
        if (staged && !linked) {
            char tag;
            ssize_t got = read(notice[0], &tag, 1);
            if (got == 1) {
                CHECK(tag == 'L');
                linked = 1;
            } else CHECK(got < 0 && errno == EAGAIN);
        }
        if (!launched && (!serial || us == 0) && (!staged || linked)) {
            CHECK(!socketpair(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0, a));
            w = fork();
            CHECK(w >= 0);
            if (!w) wifi(a[1]);
            CHECK(!close(a[1]));
            channel_fd = a[0];
            launched = 1;
        }
        if (w) reap(&w, "wifi");
        if (!u && !w) break;
        if (now_ms() >= end) {
            CHECK(!expired);
            expired = 1;
            event("deadline");
            if (u) CHECK(!kill(u, SIGKILL));
            if (w) CHECK(!kill(w, SIGKILL));
            end = now_ms()+1000;
        }
        struct pollfd p = {channel_fd, POLLIN, 0};
        if (poll(&p, 1, 10) > 0) {
            char x;
            if (recv(channel_fd, &x, 1, 0) != 1) {
                close(channel_fd);
                channel_fd = -1;
                continue;
            }
            CHECK(n < strlen(order) && x == order[n++]);
            dprintf(2, "LAB_STAGE %c\n", x);
            if (mode("ack_loss") && x == 'd') {
                close(channel_fd);
                channel_fd = -1;
                continue;
            }
            char ack[2] = {x,'\n'};
            CHECK(send(channel_fd, ack, 2, MSG_NOSIGNAL) == 2);
        }
    }
    close(notice[0]);
    if (channel_fd >= 0) close(channel_fd);
    CHECK(access("/run/net-gateway", F_OK) && access("/config/usb_gadget/lab", F_OK));
    for (int i=3; i<32; i++) CHECK(fcntl(i, F_GETFD) == -1 && errno == EBADF);
    FILE *r = fopen("/proc/net/route", "r");
    CHECK(r);
    char line[256], iface[32], dest[32];
    while (fgets(line, sizeof line, r))
        if (sscanf(line,"%31s %31s",iface,dest) == 2) CHECK(strcmp(dest, "00000000"));
    fclose(r);
    CHECK(waitpid(-1, NULL, WNOHANG) < 0 && errno == ECHILD);
    event("done");
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1],"--check-lease")) return address_matches(argv[2]);
    if (getpid()!=1 || access("/vm-only", F_OK)) return 2;
    CHECK(!mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL));
    CHECK(!mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC,NULL));
    CHECK(!mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NOEXEC,NULL));
    int fd = open("/dev/ttyAMA0", O_RDWR | O_NOCTTY | O_CLOEXEC);
    CHECK(fd >= 0);
    for (int i=0; i<3; i++) CHECK(dup2(fd, i) == i);
    if (fd>2) close(fd);
    FILE *in=fopen("/vm-only","r");
    CHECK(in && fscanf(in,"%31s",scenario)==1 && !fclose(in));
    CHECK(!fixed_bytes("/vm-key", apt_key, sizeof apt_key));
    child("/names", NULL);
    event("parent");
    experiment();
    reboot(RB_POWER_OFF);
    return 1;
}

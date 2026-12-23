// SPDX-License-Identifier: MIT
/* QEMU overlay only. Kernel helper launched by the retained virtual UDC.
 * No guest NIC except CDC-NCM in this peer's namespace. One virtio serial
 * channel per external OpenSSH connection, no host network access. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/rtnetlink.h>
#include <net/if.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <termios.h>
#include <unistd.h>
#include "link.h"

static void fail(const char *msg)
{
    dprintf(2, "H0_ERROR %s %d\n", msg, errno);
    _exit(2);
}
#define REQUIRE(x) do { if (!(x)) fail(#x); } while (0)

static int number(const char *path)
{
    FILE *f = fopen(path, "r");
    int value;
    if (!f) return -1;
    int ok = fscanf(f, "%d", &value);
    fclose(f);
    return ok == 1 ? value : -1;
}

static void witness(void)
{
    int fd = -1;
    for (int i = 0; i < 300 && fd < 0; ++i) {
        usleep(100000);
        fd = open("/dev/ttyACM0", O_RDWR|O_NOCTTY);
    }
    REQUIRE(fd >= 0);
    REQUIRE(number("/sys/class/tty/ttyACM0/device/bInterfaceNumber") == 0);
    REQUIRE(number("/sys/class/tty/ttyACM0/device/bInterfaceProtocol") == 0);
    REQUIRE(number("/sys/class/tty/ttyACM0/device/../speed") == 480);
    struct termios t;
    REQUIRE(!tcgetattr(fd, &t));
    cfmakeraw(&t);
    REQUIRE(!tcsetattr(fd, TCSANOW, &t));
    char s[2048];
    size_t used = 0;
    int lines = 0;
    while (used < sizeof(s) && lines < 3) {
        ssize_t n = read(fd, s+used, sizeof(s)-used);
        REQUIRE(n > 0);
        for (int i = 0; i < n; i++)
            if (s[used+i] == '\n' && used+i && s[used+i-1] != '\n') ++lines;
        used += n;
    }
    REQUIRE(lines >= 3);
    int log = open("/witness", O_CREAT|O_WRONLY|O_EXCL, 0600);
    REQUIRE(log >= 0 && write(log, s, used) == (ssize_t)used);
    close(log);
    dprintf(2, "H0_ACM 00 480 %.*sH0_ACM_END\n", (int)used, s);
    _exit(0);
}

static void fault(void)
{
    int pid = -1;
    for (int i = 0; i < 300 && pid <= 1; i++) {
        usleep(100000);
        pid = number("/run/sshd.pid");
    }
    REQUIRE(pid > 1);
    char path[64], exe[64];
    snprintf(path, sizeof path, "/proc/%d/exe", pid);
    ssize_t n = readlink(path, exe, sizeof(exe)-1);
    REQUIRE(n > 0);
    exe[n] = 0;
    REQUIRE(!strcmp(exe, "/bin/dropbear"));
    int sig = number("/fault");
    REQUIRE(sig == SIGSEGV || sig == SIGSTOP || sig == SIGKILL);
    REQUIRE(kill(pid, sig) == 0);
    if (sig == SIGSTOP) {
        sleep(2);
        snprintf(path, sizeof path, "/proc/%d/stat", pid);
        FILE *fp = fopen(path, "r");
        char state;
        REQUIRE(fp && fscanf(fp, "%*d %*s %c", &state) == 1 && state == 'T');
        fclose(fp);
    }
    dprintf(2, "H0_FAULT %d\n", sig);
    _exit(0);
}

static void move_peer(int pid, const char *name)
{
    int fd = socket(AF_NETLINK, SOCK_RAW|SOCK_CLOEXEC, NETLINK_ROUTE);
    struct {
        struct nlmsghdr header;
        struct ifinfomsg device;
        struct rtattr attr;
        int pid;
    } req = {
        .header = {.nlmsg_len = sizeof(req), .nlmsg_type = RTM_NEWLINK,
                   .nlmsg_flags = NLM_F_REQUEST|NLM_F_ACK, .nlmsg_seq = 1},
        .device = {.ifi_family = AF_UNSPEC, .ifi_index = (int)if_nametoindex(name)},
        .attr = {.rta_type = IFLA_NET_NS_PID, .rta_len = RTA_LENGTH(sizeof(int))},
        .pid = pid,
    };
    struct sockaddr_nl kernel = {.nl_family = AF_NETLINK};
    REQUIRE(fd >= 0 && req.device.ifi_index);
    REQUIRE(sendto(fd, &req, sizeof(req), 0, (void *)&kernel, sizeof(kernel)) == sizeof(req));
    struct { struct nlmsghdr hdr; struct nlmsgerr ack; char extra[128]; } reply;
    REQUIRE(recv(fd, &reply, sizeof(reply), 0) >= (ssize_t)NLMSG_LENGTH(sizeof(reply.ack)));
    REQUIRE(reply.hdr.nlmsg_type == NLMSG_ERROR && !reply.ack.error);
    close(fd);
}

static void pump(int in, int out)
{
    char buf[8192];
    ssize_t len = read(in, buf, sizeof buf);
    if (len <= 0) _exit(0);
    for (ssize_t p = 0, n; p < len; p += n) {
        n = write(out, buf+p, len-p);
        if (n <= 0) _exit(0);
    }
}

static void relay(const char *name, int id)
{
    char path[64], b;
    snprintf(path, sizeof path, "/dev/vport0p%d", id);
    int port = open(path, O_RDWR);
    REQUIRE(port >= 0);
    dprintf(2, "H0_CHANNEL %d\n", id);
    while (read(port, &b, 1) != 1) usleep(10000);
    int s = socket(AF_INET, SOCK_STREAM, 0);
    REQUIRE(s >= 0 && !setsockopt(s, SOL_SOCKET, SO_BINDTODEVICE, name, strlen(name)+1));
    struct sockaddr_in server = {.sin_family = AF_INET, .sin_port = htons(22)};
    REQUIRE(inet_pton(AF_INET, DEVICE_IP, &server.sin_addr) == 1);
    REQUIRE(connect(s, (void *)&server, sizeof(server)) == 0);
    REQUIRE(write(s, &b, 1) == 1);
    struct pollfd fds[] = {{port, POLLIN, 0}, {s, POLLIN, 0}};
    while (poll(fds, 2, 30000) > 0) {
        if (fds[0].revents) pump(port, s);
        if (fds[1].revents) pump(s, port);
    }
    _exit(0);
}

int main(void)
{
    int log = open("/dev/console", O_WRONLY|O_NOCTTY);
    for (int i = 0; i < 3; i++) dup2(log, i);
    if (!fork()) witness();
    if (access("/fault", F_OK) == 0) fault();
    if (access("/channels", F_OK) != 0) return 0;
    char name[IFNAMSIZ] = {0};
    for (int i = 0; i < 300 && !name[0]; i++) {
        usleep(100000);
        struct if_nameindex *list = if_nameindex();
        REQUIRE(list);
        for (struct if_nameindex *p = list; p->if_index; p++) {
            char path[128], driver[256];
            snprintf(path, sizeof path, "/sys/class/net/%s/device/driver", p->if_name);
            ssize_t n = readlink(path, driver, sizeof driver - 1);
            if (n < 8) continue;
            driver[n] = 0;
            if (strcmp(driver+n-8, "/cdc_ncm")) continue;
            snprintf(path, sizeof path, "/sys/class/net/%s/device/bInterfaceNumber", p->if_name);
            REQUIRE(number(path) == 2);
            strcpy(name, p->if_name);
        }
        if_freenameindex(list);
    }
    REQUIRE(name[0]);
    int sync[2];
    REQUIRE(!socketpair(AF_UNIX, SOCK_STREAM, 0, sync));
    int child = fork();
    REQUIRE(child >= 0);
    char token = 'A';
    if (child) {
        close(sync[1]);
        REQUIRE(read(sync[0], &token, 1) == 1);
        move_peer(child, name);
        REQUIRE(write(sync[0], &token, 1) == 1);
        return 0;
    }
    close(sync[0]);
    REQUIRE(!unshare(CLONE_NEWNET));
    REQUIRE(write(sync[1], &token, 1) == 1 && read(sync[1], &token, 1) == 1);
    close(sync[1]);
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    struct ifreq req = {0};
    strcpy(req.ifr_name, name);
    struct sockaddr_in *a = (void *)&req.ifr_addr;
    a->sin_family = AF_INET;
    REQUIRE(inet_pton(AF_INET, HOST_IP, &a->sin_addr) == 1 && !ioctl(s, SIOCSIFADDR, &req));
    a->sin_addr.s_addr = htonl(0xfffffffcU);
    REQUIRE(!ioctl(s, SIOCSIFNETMASK, &req) && !ioctl(s, SIOCGIFFLAGS, &req));
    req.ifr_flags |= IFF_UP;
    REQUIRE(!ioctl(s, SIOCSIFFLAGS, &req));
    close(s);
    dprintf(2, "H0_NCM 02 peer isolated\n");
    for (int i = 1; i <= number("/channels"); i++)
        if (!fork()) relay(name, i);
    return 0;
}

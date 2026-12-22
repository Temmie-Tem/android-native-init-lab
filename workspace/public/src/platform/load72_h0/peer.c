/* Diskless FYG8 VM only. Two NICs, a simulated PC in a separate network namespace. */
#define _GNU_SOURCE
#ifdef NDEBUG
#error H0 fixture requires assertions
#endif
#include <arpa/inet.h>
#include <assert.h>
#include <fcntl.h>
#include <linux/rtnetlink.h>
#include <net/if.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "meter.h"
#include "pair.h"
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static unsigned char apt_key[32];
#include "mac.inc"

static void address(const char *dev, const char *ip)
{
    int s = socket(AF_INET, SOCK_DGRAM, 0);
    struct ifreq r = {0};
    strcpy(r.ifr_name, dev);
    struct sockaddr_in *a = (void *)&r.ifr_addr;
    a->sin_family = AF_INET;
    a->sin_addr.s_addr = inet_addr(ip);
    assert(!ioctl(s, SIOCSIFADDR, &r));
    a->sin_addr.s_addr = htonl(0xffffff00);
    assert(!ioctl(s, SIOCSIFNETMASK, &r));
    r.ifr_flags = IFF_UP;
    assert(!ioctl(s, SIOCSIFFLAGS, &r));
    close(s);
}

static int virtual_pc(void)
{
    int home = open("/proc/self/ns/net", O_RDONLY);
    assert(home >= 0 && !unshare(CLONE_NEWNET));
    int pc = open("/proc/self/ns/net", O_RDONLY);
    assert(pc >= 0 && !setns(home, CLONE_NEWNET));
    int s = socket(AF_NETLINK, SOCK_RAW, NETLINK_ROUTE);
    struct {
        struct nlmsghdr hdr;
        struct ifinfomsg nic;
        struct rtattr attr;
        int ns;
    } msg = {
        .hdr = {sizeof msg, RTM_NEWLINK, NLM_F_REQUEST | NLM_F_ACK},
        .nic.ifi_index = if_nametoindex("eth1"),
        .attr = {RTA_LENGTH(sizeof pc), IFLA_NET_NS_FD}, .ns = pc
    };
    assert(msg.nic.ifi_index && send(s, &msg, sizeof msg, 0) == sizeof msg);
    struct { struct nlmsghdr hdr; struct nlmsgerr err; } reply;
    assert(recv(s, &reply, sizeof reply, 0) >= sizeof reply &&
           reply.hdr.nlmsg_type == NLMSG_ERROR && !reply.err.error);
    close(s);
    assert(!setns(pc, CLONE_NEWNET));
    int v6 = open("/proc/sys/net/ipv6/conf/all/disable_ipv6", O_WRONLY);
    assert(v6 >= 0 && write(v6, "1", 1) == 1);
    close(v6);
    address("eth1", PC);
    assert(!setns(home, CLONE_NEWNET));
    close(home);
    address("wlan0", PHONE);
    return pc;
}

#include "evidence.inc"

/* Logical BV21 time, actual guest memory and BOOTTIME. Hold unconnected
 * sockets across the second read as a VM-only positive control. */
static void slab_fixture(void)
{
    struct meter m = {.expiry=300000, .current.link=1};
    int sockets[128];
    for (unsigned i=0; i<=8640; i++) {
        if (i == 1)
            for (unsigned j=0; j<128; j++)
                assert((sockets[j] = socket(AF_INET, SOCK_STREAM, 0)) >= 0);
        if (i == 121)
            for (unsigned j=0; j<128; j++) close(sockets[j]);
        struct sample row;
        watchdog(&m, i*30, 1, 1);
        snapshot(&m, i*30000, &row);
        assert(!row.reason && row.seq == i+1);
        slab_sample(&row);
    }
}

static int sensors(struct sample *, unsigned, unsigned, int);
#include "load.inc"

/* Synthetic inputs only. No sensor API or access to a board. */
static int sensors(struct sample *s, unsigned now, unsigned elapsed, int fault)
{
    for (unsigned j=0; j<ZONES; j++) s->zones_mc[j] = 40000;
    s->battery_mc = 31000;
    s->gauge_ms = now;
    if (elapsed >= 1000) {
        if (fault == HOT_ZONE) s->zones_mc[ZONES-1] = 65000;
        if (fault == HOT_CELL) s->battery_mc = 42000;
        if (fault == OLD) s->gauge_ms = 0;
    }
    s->cpu_mc = s->zones_mc[ZONES-1];
    return limit(s, now, now);
}

static void load_fixture(int fault, unsigned duration)
{
    int ns = virtual_pc();
    progress = mmap(NULL, sizeof *progress, PROT_READ|PROT_WRITE, MAP_SHARED|MAP_ANONYMOUS, -1, 0);
    assert(progress != MAP_FAILED);
    for (unsigned i=0; i<MIB; i++) body[i] = record.boot[i%36];
    if (fault) {
        phase(ns, TX, 2, duration, fault);
        return;
    }
    const unsigned steps[][2] = {{TX,0},{RX,0},{NONE,1},{NONE,2},{TX,2},{RX,2}};
    for (unsigned i=0; i<sizeof steps/sizeof steps[0]; i++)
        if (phase(ns, steps[i][0], steps[i][1], duration, NORMAL)) break;
}

int main(int argc, char **argv)
{
    if (argc == 1) return 0;
    assert(argc == 2);
    alarm(!strcmp(argv[1], "--sustained") ? 1860 : !strcmp(argv[1], "--slab") ? 300 : 80);
    FILE *f = fopen("/proc/sys/kernel/random/boot_id", "r");
    assert(f && fread(record.boot, 1, sizeof record.boot, f) == sizeof record.boot);
    fclose(f);
    f = fopen("/vm-key", "r");
    assert(f && fread(apt_key, 1, sizeof apt_key, f) == sizeof apt_key);
    fclose(f);
    output = open("/dev/vport0p1", O_WRONLY);
    assert(output >= 0);
    if (!strcmp(argv[1], "--slab")) slab_fixture();
    else if (!strcmp(argv[1], "--load")) load_fixture(NORMAL, 4000);
    else if (!strcmp(argv[1], "--sustained")) load_fixture(NORMAL, 300000);
    else if (!strcmp(argv[1], "--zone")) load_fixture(HOT_ZONE, 8000);
    else if (!strcmp(argv[1], "--cell")) load_fixture(HOT_CELL, 8000);
    else if (!strcmp(argv[1], "--missing")) load_fixture(OLD, 8000);
    else if (!strcmp(argv[1], "--stall")) load_fixture(PARTIAL, 8000);
    else abort();
    close(output);
    return 0;
}

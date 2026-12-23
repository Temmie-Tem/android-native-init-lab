/* VM-only LAN. The second virtio NIC belongs to a separate guest netns.
 * Exercise real packets in both directions without any host socket. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/timex.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "peer_constants.h"
#ifndef L1_ROUTER
#define L1_ROUTER APT_HOST_IP
#endif

static int home, peer;
static char client[16], other[16];

static int status(pid_t child)
{
    int rc;
    assert(child > 0 && waitpid(child, &rc, 0) == child && WIFEXITED(rc));
    return WEXITSTATUS(rc);
}

static int command(char *const args[])
{
    pid_t child = fork();
    if (!child) {
        execv(args[0], args);
        _exit(111);
    }
    return status(child);
}
#define run(...) assert(command((char *[]){__VA_ARGS__, NULL}) == 0)
#define ip(...) run("/network/busybox", "ip", __VA_ARGS__)

static struct sockaddr_in addr(const char *host, int port)
{
    struct sockaddr_in a = {.sin_family=AF_INET, .sin_port=htons(port)};
    assert(inet_pton(AF_INET, host, &a.sin_addr)==1);
    return a;
}

static void setup(void)
{
    struct in_addr a;
    a.s_addr = htonl(ntohl(inet_addr(APT_HOST_IP))+50);
    assert(inet_ntop(AF_INET, &a, client, sizeof client));
    a.s_addr = htonl(ntohl(a.s_addr)+1);
    assert(inet_ntop(AF_INET, &a, other, sizeof other));
    run("/l1-filter");
    assert(command((char *[]){"/l1-filter", NULL}) == 1); /* exclusive table */
    run("/setup");
    ip("link","set","usb0","down");
    ip("addr","flush","dev","usb0");
    home = open("/proc/self/ns/net", O_RDONLY|O_CLOEXEC);
    assert(home >= 0 && !unshare(CLONE_NEWNET));
    peer = open("/proc/self/ns/net", O_RDONLY|O_CLOEXEC);
    assert(peer >= 0 && !setns(home, CLONE_NEWNET));
    /* Pass the namespace via a process there until the link move finishes. */
    int pipefd[2];
    assert(!pipe(pipefd));
    pid_t child = fork();
    if (!child) {
        assert(!setns(peer, CLONE_NEWNET) && write(pipefd[1],"R",1)==1);
        pause();
        _exit(1);
    }
    char byte, pid[24], cidr[24];
    assert(child>0 && read(pipefd[0],&byte,1)==1);
    snprintf(pid,sizeof pid,"%d",child);
    ip("link","set","usb0","netns",pid);
    kill(child,SIGKILL);
    waitpid(child,NULL,0);
    snprintf(cidr,sizeof cidr,"%s/24",client);
    ip("addr","add",cidr,"dev","wlan0");
    ip("link","set","wlan0","up");
    assert(!setns(peer, CLONE_NEWNET));
    ip("addr","add",APT_HOST_IP "/24","dev","usb0");
    if (strcmp(L1_ROUTER, APT_HOST_IP))
        ip("addr","add",L1_ROUTER "/24","dev","usb0");
    snprintf(cidr,sizeof cidr,"%s/24",other);
    ip("addr","add",cidr,"dev","usb0");
    ip("link","set","usb0","up");
    assert(!setns(home, CLONE_NEWNET));
}

static int endpoint(int ns, int type, const char *host, int port)
{
    assert(!setns(ns, CLONE_NEWNET));
    int s = socket(AF_INET, type | SOCK_CLOEXEC | SOCK_NONBLOCK, 0), one=1;
    struct sockaddr_in a = addr(host, port);
    assert(s>=0 && !setsockopt(s,SOL_SOCKET,SO_REUSEADDR,&one,sizeof one));
    assert(!bind(s,(void *)&a,sizeof a) && !setns(home, CLONE_NEWNET));
    return s;
}

static int ready(int s, int timeout)
{
    struct pollfd p = {s,POLLIN,0};
    int n = poll(&p,1,timeout);
    assert(n>=0);
    return n>0;
}

static void tcp(const char *from, int port, int allowed)
{
    int server = endpoint(home,SOCK_STREAM,client,port);
    int probe = endpoint(peer,SOCK_STREAM,from,0);
    struct sockaddr_in dst = addr(client,port);
    assert(!listen(server,1));
    assert(connect(probe,(void *)&dst,sizeof dst)<0 && errno==EINPROGRESS);
    assert(ready(server,allowed ? 2000 : 600)==allowed);
    if (allowed) {
        int c = accept(server,NULL,NULL);
        assert(c>=0 && write(c,"A",1)==1 && ready(probe,1000));
        char b;
        assert(read(probe,&b,1)==1 && b=='A');
        close(c);
    }
    close(server);
    close(probe);
    printf("L1 tcp port=%d bound=%d allowed=%d\n",port,!strcmp(from,APT_HOST_IP),allowed);
}

static void udp(int port, int allowed)
{
    const char *host = port == 67 ? L1_ROUTER : APT_HOST_IP;
    int server = endpoint(peer,SOCK_DGRAM,host,port);
    int probe = endpoint(home,SOCK_DGRAM,client,68);
    struct sockaddr_in dst = addr(host,port);
    int sent = sendto(probe,"Q",1,0,(void *)&dst,sizeof dst);
    assert((sent==1 || (!allowed && errno==EPERM)) && ready(server,500)==allowed);
    if (allowed) {
        char b;
        socklen_t n=sizeof dst;
        assert(recvfrom(server,&b,1,0,(void *)&dst,&n)==1 && b=='Q');
        assert(sendto(server,"R",1,0,(void *)&dst,n)==1 && ready(probe,1000));
        assert(read(probe,&b,1)==1 && b=='R');
    }
    close(server);
    close(probe);
    printf("L1 udp port=%d allowed=%d\n",port,allowed);
}

static long pending(void)
{
    struct timex t = {.modes=ADJ_OFFSET_SS_READ};
    assert(adjtimex(&t)>=0 && (t.status & STA_UNSYNC));
    return t.offset;
}

static void sample(int s, int valid, int cold)
{
    assert(ready(s,65000));
    uint32_t q[12],r[12]={htonl(0x24020000)};
    struct sockaddr_in src;
    socklen_t size=sizeof src;
    assert(recvfrom(s,q,sizeof q,0,(void *)&src,&size)==sizeof q);
    assert(q[0]==htonl(0x23000000));
    if (valid)
        memcpy(r+6,q+10,8);
    struct timespec ts;
    assert(!clock_gettime(CLOCK_REALTIME,&ts));
    r[8]=r[10]=htonl(2208988800ULL+(cold ? 2208988800ULL : ts.tv_sec+1));
    r[9]=r[11]=htonl(((uint64_t)ts.tv_nsec<<32)/1000000000);
    assert(sendto(s,r,sizeof r,0,(void *)&src,size)==sizeof r);
    usleep(300000);
    long offset=pending();
    struct timespec now;
    assert(!clock_gettime(CLOCK_REALTIME,&now));
    if (!valid)
        assert(offset==0 && now.tv_sec<500);
    else if (cold)
        assert(offset==0 && now.tv_sec>=2208988800LL && now.tv_sec<=2208988801LL);
    else {
        assert(offset>900000 && offset<1100000);
        sleep(3);
        assert(pending()<offset);
    }
    printf("L1 SNTP valid=%d cold=%d pending_us=%ld\n",valid,cold,pending());
}

int main(void)
{
    setbuf(stdout,NULL);
    setup();
    tcp(APT_HOST_IP,2222,1);
    tcp(APT_HOST_IP,8080,1);
    tcp(other,8080,0);
    tcp(APT_HOST_IP,47649,0);
    udp(67,1);
    udp(APT_CONTROL_PORT,1);
    udp(9999,0);
    int s = endpoint(peer,SOCK_DGRAM,APT_HOST_IP,123);
    struct timespec cold = {.tv_sec=300};
    assert(!clock_settime(CLOCK_REALTIME,&cold));
    pid_t child=fork();
    if (!child) {
        execl("/l1-time","l1-time",NULL);
        _exit(111);
    }
    assert(child>0);
    sample(s,0,1);  /* Wrong origin must not consume the step. */
    sample(s,1,1);  /* First valid server timestamp is in era 1. */
    sample(s,1,0);
    sample(s,1,0);
    close(s);
    ip("link","set","wlan0","down");
    assert(status(child)==0);
    run("/l1-filter","show");
    puts("L1 network PASS");
    return 0;
}

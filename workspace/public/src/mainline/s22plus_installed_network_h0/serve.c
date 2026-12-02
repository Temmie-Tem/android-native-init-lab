/* One bounded inetd-mode sshd, with a WLAN-only listener and fixed LAN peer. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <net/if.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include "lan-peer.h"

int main(int argc, char **argv)
{
    struct timespec now;
    struct sockaddr_in peer = {0}, local = {.sin_family=AF_INET, .sin_port=htons(2222)};
    struct in_addr admitted;
    const char *interface = "wlan0", *host = G0Q_LAN_PEER;
#ifdef G0Q_BASE_V1
    struct stat privsep;
    if ((mkdir("/run/sshd",0700) && errno!=EEXIST) || lstat("/run/sshd",&privsep) ||
        !S_ISDIR(privsep.st_mode) || privsep.st_uid!=0 || (privsep.st_mode&022)) return 1;
    if (argc == 3 && !strcmp(argv[1], "usb")) {
#ifdef G0Q_BASE_V1_VM
        interface = "eth0";
#else
        interface = "usb0";
#endif
        host = argv[2]; /* Verified peer of the original control stream. */
    } else if (argc != 1) return 1;
#else
    (void)argc;
    (void)argv;
#endif
    struct ifreq req = {0};
    snprintf(req.ifr_name,sizeof(req.ifr_name),"%s",interface);
    int server=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    if (server<0 || inet_pton(AF_INET,host,&admitted)!=1 ||
        setsockopt(server,SOL_SOCKET,SO_BINDTODEVICE,interface,strlen(interface)+1) ||
#ifdef G0Q_BASE_V1
        setsockopt(server,SOL_SOCKET,SO_DONTROUTE,&(int){1},sizeof(int)) ||
#endif
        ioctl(server,SIOCGIFADDR,&req)) return 1;
    local.sin_addr=((struct sockaddr_in *)&req.ifr_addr)->sin_addr;
    if (local.sin_addr.s_addr==0 || bind(server,(void *)&local,sizeof(local)) || listen(server,1)) return 1;
    /* Announce readiness to the sealed parent only after binding this address. */
    if (write(1,"R",1)!=1 || close(1)) return 1;
    struct pollfd ready={.fd=server,.events=POLLIN};
    int client;
#ifdef G0Q_BASE_V1
    for (;;) {
        if (clock_gettime(CLOCK_BOOTTIME,&now) || now.tv_sec>=505) return 1;
        int ms=(505-now.tv_sec)*1000-now.tv_nsec/1000000;
        int rc=poll(&ready,1,ms);
        if (rc<0 && errno==EINTR) continue;
        if (rc!=1 || !(ready.revents&POLLIN)) return 1;
        socklen_t n=sizeof(peer);
        client=accept4(server,(void *)&peer,&n,SOCK_CLOEXEC);
        if (client<0 && errno==EINTR) continue;
        if (client<0) return 1;
        if (n==sizeof(peer) && peer.sin_family==AF_INET && peer.sin_addr.s_addr==admitted.s_addr) break;
        close(client);
    }
    if (close(server)) return 1;
#else
    if (clock_gettime(CLOCK_BOOTTIME,&now) || now.tv_sec>=505) return 1;
    int ms=(505-now.tv_sec)*1000;
    if (poll(&ready,1,ms<30000?ms:30000)!=1) return 1;
    socklen_t n=sizeof(peer);
    client=accept4(server,(void *)&peer,&n,SOCK_CLOEXEC);
    if (client<0 || n!=sizeof(peer) || peer.sin_family!=AF_INET ||
        peer.sin_addr.s_addr!=admitted.s_addr || close(server)) return 1;
#endif
    /* stdout was closed, so accept4 may return fd 1. Clear CLOEXEC on both. */
    if (dup2(client,0)<0 || dup2(0,1)<0) return 1;
    if (client>2) close(client);
    char *const args[]={"/usr/sbin/sshd","-i","-e","-f","/run/net/sshd_config",NULL};
    char *const env[]={"PATH=/usr/sbin:/usr/bin", "LANG=C",NULL};
    execve(args[0],args,env);
    return 1;
}

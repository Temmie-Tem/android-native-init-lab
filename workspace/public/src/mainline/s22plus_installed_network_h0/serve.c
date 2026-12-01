/* One bounded inetd-mode sshd, with a WLAN-only listener and fixed LAN peer. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <net/if.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#include "lan-peer.h"

int main(void)
{
    struct timespec now;
    struct sockaddr_in peer = {0}, local = {.sin_family=AF_INET, .sin_port=htons(2222)};
    struct in_addr admitted;
    struct ifreq req = {.ifr_name="wlan0"};
    socklen_t n = sizeof(peer);
    int server=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    if (server<0 || inet_pton(AF_INET,G0Q_LAN_PEER,&admitted)!=1 ||
        setsockopt(server,SOL_SOCKET,SO_BINDTODEVICE,"wlan0",sizeof("wlan0")) ||
        ioctl(server,SIOCGIFADDR,&req)) return 1;
    local.sin_addr=((struct sockaddr_in *)&req.ifr_addr)->sin_addr;
    if (local.sin_addr.s_addr==0 || bind(server,(void *)&local,sizeof(local)) || listen(server,1)) return 1;
    /* Announce readiness to the sealed parent only after binding this address. */
    if (write(1,"R",1)!=1 || close(1)) return 1;
    if (clock_gettime(CLOCK_BOOTTIME,&now) || now.tv_sec>=505) return 1;
    struct pollfd ready={.fd=server,.events=POLLIN};
    int ms=(505-now.tv_sec)*1000;
    if (poll(&ready,1,ms<30000?ms:30000)!=1) return 1;
    int client=accept4(server,(void *)&peer,&n,SOCK_CLOEXEC);
    if (client<0 || n!=sizeof(peer) || peer.sin_family!=AF_INET ||
        peer.sin_addr.s_addr!=admitted.s_addr || close(server)) return 1;
    /* stdout was closed, so accept4 may return fd 1. Clear CLOEXEC on both. */
    if (dup2(client,0)<0 || dup2(0,1)<0) return 1;
    if (client>2) close(client);
    char *const args[]={"/usr/sbin/sshd","-i","-e","-f","/run/net/sshd_config",NULL};
    char *const env[]={"PATH=/usr/sbin:/usr/bin", "LANG=C",NULL};
    execve(args[0],args,env);
    return 1;
}

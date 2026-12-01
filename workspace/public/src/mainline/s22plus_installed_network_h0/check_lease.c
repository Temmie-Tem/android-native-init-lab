#include <arpa/inet.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <stdint.h>
#include <string.h>

static int parse(const char *s, uint32_t *v) {
    struct in_addr a;
    if (!s || inet_pton(AF_INET,s,&a)!=1) return 0;
    *v=ntohl(a.s_addr);
    return 1;
}
static int private_lan(uint32_t a) {
    return (a>>24)==10 || (a>>20)==0xac1 || (a>>16)==0xc0a8;
}
int main(int argc,char **argv) {
    uint32_t ip,mask,gateway;
    if (argc!=4 || !parse(argv[1],&ip) || !parse(argv[2],&mask) || !parse(argv[3],&gateway)) return 1;
    uint32_t host=~mask, first=ip&mask, last=first|host;
    if (!mask || host<3 || (host&(host+1)) || !private_lan(first) || !private_lan(last) ||
        (gateway&mask)!=first || gateway==ip || ip==first || ip==last || gateway==first || gateway==last) return 1;
    struct ifaddrs *list;
    if (getifaddrs(&list)) return 1;
    int ok=1;
    for (struct ifaddrs *p=list;p;p=p->ifa_next) {
        if (!p->ifa_addr || p->ifa_addr->sa_family!=AF_INET || !strcmp(p->ifa_name,"wlan0")) continue;
        if (!p->ifa_netmask) {ok=0;break;}
        uint32_t addr=ntohl(((struct sockaddr_in *)p->ifa_addr)->sin_addr.s_addr);
        uint32_t other=ntohl(((struct sockaddr_in *)p->ifa_netmask)->sin_addr.s_addr);
        if (first<=((addr&other)|~other) && last>=(addr&other)) {ok=0;break;}
    }
    freeifaddrs(list);
    return ok?0:1;
}

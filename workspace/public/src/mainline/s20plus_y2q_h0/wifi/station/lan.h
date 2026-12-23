// SPDX-License-Identifier: MIT
/* A single Dropbear inetd session on the assigned WLAN address. Both the
 * SYN filter and the accepted socket check use the packaged PC binding. */
#include <arpa/inet.h>
#include <linux/filter.h>
#include <net/if.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>

static pid_t listener;
static int wlan_ssh(void)
{
    struct ifreq req = {.ifr_name = "wlan0"};
    struct in_addr pc;
    char buf[INET_ADDRSTRLEN];
    if (read_one("/etc/station.pc",buf,sizeof buf)<1 || inet_pton(AF_INET,buf,&pc)!=1)
        return 61;
    int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    if (fd<0) return 62;
    struct sock_filter rules[] = {
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS, SKF_NET_OFF + 12),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,ntohl(pc.s_addr),0,1),
        BPF_STMT(BPF_RET|BPF_K,~0U),
        BPF_STMT(BPF_RET|BPF_K,0),
    };
    struct sock_fprog filter={.len=4,.filter=rules};
    int rc=63;
    if (ioctl(fd,SIOCGIFADDR,&req) ||
        setsockopt(fd,SOL_SOCKET,SO_BINDTODEVICE,"wlan0",6) ||
        setsockopt(fd,SOL_SOCKET,SO_ATTACH_FILTER,&filter,sizeof filter)) goto out;
    struct sockaddr_in local;
    memcpy(&local,&req.ifr_addr,sizeof local);
    local.sin_port=htons(2222);
    if (!local.sin_addr.s_addr || local.sin_addr.s_addr==pc.s_addr ||
        bind(fd,(void *)&local,sizeof local) || listen(fd,1)) goto out;
    listener=fork();
    if (listener<0) goto out;
    if (listener==0) {
        if (prctl(PR_SET_PDEATHSIG,SIGTERM) || getppid()==1) _exit(1);
        int left=490-now();
        struct pollfd p={.fd=fd,.events=POLLIN};
        if (left<=0 || poll(&p,1,left*1000)!=1) _exit(1);
        struct sockaddr_in remote;
        socklen_t n=sizeof remote;
        int client=accept(fd,(void *)&remote,&n);
        close(fd);
        if (client<0 || n!=sizeof remote || remote.sin_addr.s_addr!=pc.s_addr ||
            dup2(client,0)<0 || dup2(client,1)<0) _exit(1);
        close(client);
        char *args[]={"/bin/dropbear","-i","-s","-w","-j","-k","-I","60","-r","/etc/host",NULL};
        char *env[]={"PATH=/bin",NULL};
        execve(args[0],args,env);
        _exit(1);
    }
    rc=0;
out:
    close(fd);
    return rc;
}

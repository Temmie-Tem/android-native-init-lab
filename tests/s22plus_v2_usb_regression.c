/* QEMU only. Both halves of a dummy USB bus are inside the isolated guest.
 * A separate network namespace prevents local IP loopback. No backing disk. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/rtnetlink.h>
#include <net/if.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "lab-address.h"

static int peer;
static unsigned long stamp(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_BOOTTIME,&ts)) _exit(90);
    return ts.tv_sec*1000UL+ts.tv_nsec/1000000;
}
static void die(int line) {
    dprintf(2,"VM_ERROR %d %d\n",line,errno);
    if (getpid()==1) reboot(RB_POWER_OFF);
    _exit(87);
}
#define MUST(c) do { if (!(c)) die(__LINE__); } while (0)

static int field(const char *path, const char *expected) {
    char text[128];
    int f=open(path,O_RDONLY|O_CLOEXEC);
    if (f<0) return 0;
    int n=read(f,text,sizeof(text)-1);
    close(f);
    if (n<1) return 0;
    text[n]=0;
    text[strcspn(text,"\n")]=0;
    return !strcmp(text,expected);
}

static void move_link(unsigned int index, int pid) {
    struct {
        struct nlmsghdr hdr;
        struct ifinfomsg info;
        struct rtattr attr;
        int ns;
    } m={.hdr={.nlmsg_len=sizeof(m), .nlmsg_type=RTM_NEWLINK,
               .nlmsg_flags=NLM_F_REQUEST|NLM_F_ACK,.nlmsg_seq=1},
         .info={.ifi_family=AF_UNSPEC,.ifi_index=index},
         .attr={.rta_len=RTA_LENGTH(sizeof(int)),.rta_type=IFLA_NET_NS_PID},.ns=pid};
    int fd=socket(AF_NETLINK,SOCK_RAW|SOCK_CLOEXEC,NETLINK_ROUTE);
    MUST(fd>=0 && send(fd,&m,sizeof(m),0)==sizeof(m));
    struct {struct nlmsghdr h; struct nlmsgerr err; char rest[256];} r;
    MUST(recv(fd,&r,sizeof(r),0)>=(int)(sizeof(r.h)+sizeof(r.err)) &&
         r.h.nlmsg_type==NLMSG_ERROR && !r.err.error);
    close(fd);
}

static void client(int chan) {
    MUST(!unshare(CLONE_NEWNET));
    MUST(write(chan,"Y",1)==1);
    char name[IFNAMSIZ]={0};
    ssize_t got=read(chan,name,sizeof(name));
    if (!got && strcmp(SERIAL,EXPECTED)) _exit(0);
    MUST(got==sizeof(name));
    close(chan);
    struct ifreq req={0};
    memcpy(req.ifr_name,name,sizeof(name));
    struct sockaddr_in *ip=(void *)&req.ifr_addr;
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    ip->sin_family=AF_INET;
    MUST(fd>=0 && inet_pton(AF_INET,HOST_IP,&ip->sin_addr)==1 && !ioctl(fd,SIOCSIFADDR,&req));
    MUST(inet_pton(AF_INET,MASK,&ip->sin_addr)==1 && !ioctl(fd,SIOCSIFNETMASK,&req));
    MUST(!ioctl(fd,SIOCGIFFLAGS,&req));
    req.ifr_flags|=IFF_UP;
    MUST(!ioctl(fd,SIOCSIFFLAGS,&req));
    close(fd);
    execl("/client","client",HOST_IP,DEVICE_IP,REQUEST,RESPONSE,NULL);
    die(__LINE__);
}

static void observe(void) {
    int f[2];
    MUST(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,f));
    pid_t child=fork();
    MUST(child>=0);
    if (!child) { close(f[0]);client(f[1]);_exit(90); }
    char ready;
    close(f[1]);
    MUST(read(f[0],&ready,1)==1 && ready=='Y');
    char dir[256]={0};
    while (stamp()<55000 && !*dir) {
        DIR *usb=opendir("/sys/bus/usb/devices");
        MUST(usb);
        struct dirent *e;
        while ((e=readdir(usb))) {
            if (!strchr(e->d_name,'-') || strlen(e->d_name)>30) continue;
            char path[256];
            snprintf(path,sizeof(path),"/sys/bus/usb/devices/%.30s/serial",e->d_name);
            if (field(path,SERIAL)) {
                snprintf(dir,sizeof(dir),"/sys/bus/usb/devices/%.30s",e->d_name);
                break;
            }
        }
        closedir(usb);
        if (!*dir) usleep(10000);
    }
    MUST(*dir);
    dprintf(2,"VM_ENUM %lu\n",stamp());
    if (strcmp(SERIAL,EXPECTED)) {
        dprintf(2,"VM_WRONG_EXPECTATION %lu\n",stamp());
        close(f[0]);
        int status;
        MUST(waitpid(child,&status,0)==child && WIFEXITED(status) && WEXITSTATUS(status)==0);
        _exit(0);
    }
    char name[IFNAMSIZ]={0};
    while (stamp()<57000 && !*name) {
        DIR *net=opendir("/sys/class/net");
        MUST(net);
        struct dirent *e;
        while ((e=readdir(net))) {
            if (strlen(e->d_name)>=IFNAMSIZ) continue;
            char p[128],target[256];
            snprintf(p,sizeof(p),"/sys/class/net/%.15s/address",e->d_name);
            if (!field(p,HOST_MAC)) continue;
            snprintf(p,sizeof(p),"/sys/class/net/%.15s/device/driver",e->d_name);
            int n=readlink(p,target,sizeof(target)-1);
            if (n<0) continue;
            target[n]=0;
            MUST(strrchr(target,'/') && !strcmp(strrchr(target,'/'),"/cdc_ncm"));
            strcpy(name,e->d_name);
            break;
        }
        closedir(net);
        if (!*name) usleep(10000);
    }
    MUST(*name && if_nametoindex(name));
    dprintf(2,"VM_NCM %lu\n",stamp());
    move_link(if_nametoindex(name),child);
    MUST(write(f[0],name,sizeof(name))==sizeof(name));
    close(f[0]);
    int status;
    MUST(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
    _exit(0);
}

extern int __real_m4_start_return_owner(void);
int __wrap_m4_start_return_owner(void) {
    MUST(getpid()==1 && !access("/regression-vm",F_OK));
    int result=__real_m4_start_return_owner();
    MUST(!result);
    dprintf(2,"VM_GUARD %lu\n",stamp());
    const char *modules[]={"/mii.ko","/usbnet.ko","/cdc_ether.ko","/cdc_ncm.ko","/dummy_hcd.ko"};
    for (int i=0;i<5;i++) {
        int fd=open(modules[i],O_RDONLY|O_CLOEXEC);
        MUST(fd>=0 && !syscall(SYS_finit_module,fd,"",0));
        close(fd);
    }
    MUST(!access("/sys/class/udc/dummy_udc.0",F_OK));
    peer=fork();
    MUST(peer>=0);
    if (!peer) observe();
    return 0;
}

/* Stop at the real PID 1 return request, before attempting a platform reboot. */
int __wrap_m4_request_end(const char *dir,char mode) {
    MUST(getpid()==1 && !strcmp(dir,"/control") && mode=='D');
    dprintf(2,"VM_RETURN_REQUEST %lu\n",stamp());
    int status;
    MUST(waitpid(peer,&status,0)==peer && WIFEXITED(status) && !WEXITSTATUS(status));
    dprintf(2,"VM_END\n");
    reboot(RB_POWER_OFF);
    _exit(98);
}

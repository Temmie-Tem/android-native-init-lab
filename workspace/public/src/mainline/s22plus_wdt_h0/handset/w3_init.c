/* RAM-only bootstrap. Generated board.inc contains the retained USB route and
 * Download platform predicates. Neither the TLS handler nor reader can reset. */
#define _GNU_SOURCE
#include <sched.h>
#include <sys/sysinfo.h>
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <linux/fs.h>
#include <linux/reboot.h>
#include <net/if.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <linux/watchdog.h>
#include "board.inc"

#define W3_PINGS 3
#define SERVICE_END 780000U
#define FALLBACK 825000U
#define LAST_RESET 840000U
extern int backup_pass_budget(int, const unsigned char *, unsigned, uint64_t, uint64_t);

static int drop(void)
{
    return prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0) || setgroups(0,NULL) || setgid(65534) || setuid(65534);
}
static int nextbyte(int fd, char expected)
{
    char v;
    return read(fd,&v,1)==1 && v==expected ? 0 : -1;
}
static void timer_owner(int command)
{
    int requested=0;
    while (now_ms()<FALLBACK) {
        struct pollfd p={command,POLLIN,0};
        int timeout=(int)(FALLBACK-now_ms());
        if(timeout<=0) break;
        int rc=poll(&p,1,timeout);
        if(rc<0 && errno==EINTR)continue;
        if(rc>0 && !nextbyte(command,'R'))requested=1;
        break;
    }
    if(!requested && now_ms()<FALLBACK) {
        struct timespec end={FALLBACK/1000,0};
        while(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&end,NULL)==EINTR) {}
    }
    if(now_ms()>=LAST_RESET || !recovery_platform_ready() || now_ms()>=LAST_RESET)_exit(70);
    dprintf(2,"BACKUP_RETURN owner=single reason=%s boottime_ms=%llu\n",
            requested?"requested":"timer",(unsigned long long)now_ms());
    if(now_ms()<LAST_RESET)
        syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,LINUX_REBOOT_CMD_RESTART2,"download");
    _exit(71);
}

static int accept_peer(const char *iface)
{
    int s=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct sockaddr_in local={.sin_family=AF_INET,.sin_port=htons(47649)};
    struct in_addr expected;
    if(s<0 || setsockopt(s,SOL_SOCKET,SO_BINDTODEVICE,iface,strlen(iface)+1) ||
       inet_pton(AF_INET,canary_device_ip,&local.sin_addr)!=1 ||
       inet_pton(AF_INET,canary_host_ip,&expected)!=1 ||
       bind(s,(struct sockaddr *)&local,sizeof local) || listen(s,1)) return -1;
    while(now_ms()<120000) {
        struct pollfd p={s,POLLIN,0};
        int rc=poll(&p,1,200);
        if(rc<0 && errno==EINTR)continue;
        if(rc<0)break;
        if(!rc){
#ifndef BACKUP_VM
            uint64_t tick=now_ms();
            if(tick<deadline && deadline-tick>=MX_TICK_GUARD_MS)mx_tick();
#endif
            continue;
        }
        struct sockaddr_in peer;socklen_t n=sizeof peer;
        int c=accept4(s,(struct sockaddr *)&peer,&n,SOCK_CLOEXEC);
        close(s);
        if(c<0 || n!=sizeof peer || peer.sin_family!=AF_INET || peer.sin_addr.s_addr!=expected.s_addr){
            if(c>=0)close(c);
            return -1;
        }
        return c;
    }
    close(s);return -1;
}

#include "s22plus_fyg8_max77705_result_parser.inc.c"
#include "phase_peer.h"
static void must(int rc,const char *why){if(rc<0){dprintf(2,"W12_STATION_FAIL %s\n",why);_exit(81);}}
static void syswrite(const char *path,const char *value){
    int fd=open(path,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);must(fd,path);
    if(write(fd,value,strlen(value))!=(ssize_t)strlen(value))_exit(84);
    must(close(fd),path);
}
static void child(const char *bin,const char *arg){
    pid_t p=fork();if(!p){execl(bin,bin,arg,NULL);_exit(82);}
    int st;if(p<0||waitpid(p,&st,0)!=p||!WIFEXITED(st)||WEXITSTATUS(st))_exit(83);
}
static int fixed_bytes(const char *p,unsigned char *v,size_t n)
{
    int f=open(p,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);if(f<0)return -1;
    size_t off=0;while(off<n){ssize_t k=read(f,v+off,n-off);if(k<=0){close(f);return -1;}off+=k;}
    char extra;int ok=read(f,&extra,1)==0;close(f);return ok?0:-1;
}
#ifndef BACKUP_VM
#include "station.inc"
#else
static void board_station(void) {
    int f=socket(AF_INET,SOCK_DGRAM,0);must(f,"virtual NIC");
    struct ifreq i={0};strcpy(i.ifr_name,APT_NET_IF);struct sockaddr_in *a=(void*)&i.ifr_addr;
    a->sin_family=AF_INET;inet_pton(AF_INET,"192.0.2.2",&a->sin_addr);
    must(ioctl(f,SIOCSIFADDR,&i),"virtual address");inet_pton(AF_INET,"255.255.255.0",&a->sin_addr);
    must(ioctl(f,SIOCSIFNETMASK,&i),"virtual mask");must(ioctl(f,SIOCGIFFLAGS,&i),"virtual flags");
    i.ifr_flags|=IFF_UP;must(ioctl(f,SIOCSIFFLAGS,&i),"virtual up");close(f);
}
#endif
/* Switch permission with bounded retries. Each attempt is a fresh request: apt_call draws a fresh
 * nonce and the body carries the guest ms at that attempt; the receive timeout is 3 s. 'R' is accepted
 * (before 119 s); any authenticated other answer ('D') ends the session at once; an error, a timeout or
 * an unauthenticated reply waits 1 s and tries again. No attempt starts at or after guest 105000 ms,
 * inside the owner's 0 < ms < 110000 check and the permit window it already covered for one request.
 * Safety: the host owner publishes switch-consumed.json exclusively BEFORE it sends 'R'. A retry after a
 * lost 'R' is therefore answered 'D' (the permit is consumed) and this boot goes to Download; a retry
 * never re-sends an earlier request, and there is no path to a second permit. */
static int acquire_route(void)
{
    struct apt_peer peer={0};unsigned char uuid[37];
    if(now_ms()>=105000 || fixed_bytes("/proc/sys/kernel/random/boot_id",uuid,sizeof(uuid)) ||
       fixed_bytes("/identity/binding",peer.task,32) || fixed_bytes("/wifi.key",apt_key,32) ||
       uuid[36]!='\n')return 0;
    unsigned i=0,j=0;
    while(i<36){
        if(i==8||i==13||i==18||i==23){if(uuid[i++]!='-')return 0;continue;}
        unsigned v;if(sscanf((char*)uuid+i,"%2x",&v)!=1 || j>=16)return 0;
        peer.boot[j++]=v;i+=2;
    }
    if(j!=16)return 0;
    for(unsigned n=1;;n++){
        uint64_t start=now_ms();
        if(start>=105000)return 0;
        unsigned char reply=0,body[41]={1};
        apt_w64(body+1,start);apt_sha("W12/USB-route/1",15,body+9);
        int err=apt_call(&peer,5,body,sizeof(body),&reply,1,3);
        dprintf(2,"W12_SWITCH_ATTEMPT n=%u err=%d reply=%c guest_ms=%llu\n",n,err,
                err?'-':(reply=='R'||reply=='D'?reply:'?'),(unsigned long long)start);
        if(!err)return reply=='R' && now_ms()<119000;
        struct timespec pause={1,0};while(nanosleep(&pause,&pause)<0 && errno==EINTR){}
    }
}
static int read_state(int enabled)
{
    char buf[100]; unsigned long ret,flags,age,extra;
    int f=open("/sys/module/g0q_gunyah_wdt_reg/parameters/status",O_RDONLY|O_CLOEXEC);
    if(f<0)return 0;
    ssize_t n=read(f,buf,sizeof(buf)-1);close(f);
    if(n<=0)return 0;
    buf[n]=0;
    return sscanf(buf,"%lu %lu %lu %lu",&ret,&flags,&age,&extra)==4 &&
           ret==0 && flags==(unsigned)enabled;
}
static int load_once(const char *name)
{
    int f=open(name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(f<0)return -1;
    int rc=syscall(SYS_finit_module,f,"",0);close(f);return rc;
}
static int same_inode(const char *left,const char *right)
{
    struct stat a,b;
    return !stat(left,&a)&&!stat(right,&b)&&a.st_dev==b.st_dev&&a.st_ino==b.st_ino;
}
static int check_device(void)
{
    unsigned maj,min;char buf[64];struct stat node;
    int f=open("/sys/class/watchdog/watchdog0/dev",O_RDONLY|O_CLOEXEC);
    if(f<0)return 0;
    ssize_t n=read(f,buf,sizeof(buf)-1);close(f);if(n<=0)return 0;buf[n]=0;
    return sscanf(buf,"%u:%u",&maj,&min)==2 && !stat("/dev/watchdog0",&node) &&
        S_ISCHR(node.st_mode) && node.st_rdev==makedev(maj,min) &&
        same_inode("/sys/class/watchdog/watchdog0/device","/sys/bus/platform/devices/gunyah-wdt") &&
        same_inode("/sys/class/watchdog/watchdog0/device/driver","/sys/bus/platform/drivers/gunyah-wdt");
}
static int continued(int fd,unsigned char step)
{
    struct pollfd p={fd,POLLIN,0};
    return send(fd,&step,1,MSG_NOSIGNAL)==1 && poll(&p,1,6000)>0 && !nextbyte(fd,step);
}
static int w3_disarm(int f,const char *why)
{
    int magic=(write(f,"V",1)==1),closed=(close(f)==0);
    if(!magic || !closed || !read_state(0)){dprintf(2,"W12_DISARM_UNCERTAIN %s\n",why);return 4;}
    dprintf(2,"W3_DISARMED %s\n",why);return 0;
}
/* W3: arm, ping only while the host acknowledges progress, record the host-acknowledged fault-entry
 * marker, then one RAM-only IRQ-off stall on the highest online CPU with the watchdog fd held open.
 * The coordinator and every watchdog call it makes stay on CPU 0. */
static int exercise(int ctl)
{
    struct pollfd p={ctl,POLLIN,0};
    if(poll(&p,1,16000)<=0 || nextbyte(ctl,'A') || !continued(ctl,0)){
        dprintf(2,"W12_BEFORE_OPEN_SKIP\n");return 1;
    }
    cpu_set_t own;CPU_ZERO(&own);CPU_SET(0,&own);
    int cpus=get_nprocs();
    if(cpus<2 || sched_setaffinity(0,sizeof own,&own))return 2;
    /* No in-kernel lockup detector may compete with the hypervisor bite. */
    if(access("/proc/sys/kernel/watchdog",F_OK)==0 || errno!=ENOENT)return 2;
    if(load_once("/reg.ko") || !read_state(0) || load_once("/driver.ko") ||
       !check_device() || !read_state(0))return 2;
    int f=open("/dev/watchdog0",O_WRONLY|O_CLOEXEC);if(f<0)return 3;
    dprintf(2,"W12_OPEN\n");
    struct watchdog_info info={0};
    int timeout=0,unused=0;
    int ok=ioctl(f,WDIOC_GETSUPPORT,&info)==0 &&
      !strcmp((char *)info.identity,"Gunyah Watchdog") && (info.options&WDIOF_MAGICCLOSE) &&
      ioctl(f,WDIOC_GETTIMEOUT,&timeout)==0 && timeout==32;
    uint64_t last_ping=0;
    for(int i=0;i<W3_PINGS && ok;i++){
        if(i){
            struct timespec wait={5,0};while(nanosleep(&wait,&wait)<0 && errno==EINTR){}
            ok=continued(ctl,i);
        }
        if(ok){ok=ioctl(f,WDIOC_KEEPALIVE,&unused)==0 && read_state(1);last_ping=now_ms();}
    }
    if(!ok){int d=w3_disarm(f,"progress");return d?d:5;}
    unsigned char marker='S';
    if(send(ctl,&marker,1,MSG_NOSIGNAL)!=1 || poll(&p,1,6000)<=0 || nextbyte(ctl,'K')){
        int d=w3_disarm(f,"marker");return d?d:7;
    }
    if(!read_state(1)){int d=w3_disarm(f,"status");return d?d:7;}
    int victim=cpus-1;
    dprintf(2,"W3_STALL_ENTER cpu=%d last_ping_ms=%llu now_ms=%llu\n",victim,
            (unsigned long long)last_ping,(unsigned long long)now_ms());
    pid_t s=fork();
    if(!s){
        cpu_set_t one;CPU_ZERO(&one);CPU_SET(victim,&one);
        if(sched_setaffinity(0,sizeof one,&one))_exit(91);
        int m=open("/stall.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        if(m<0)_exit(92);
        syscall(SYS_finit_module,m,"arm=W3-IRQOFF-STALL-ONE-CPU",0);
        _exit(93);
    }
    if(s<0){int d=w3_disarm(f,"fork");return d?d:8;}
    /* Progress is the stall child's completion; no ping is sent while it has not completed.
     * The fd stays open, so the watchdog bites about 32 s after last_ping. */
    uint64_t entered=now_ms();
    for(;;){
        int st;
        if(waitpid(s,&st,WNOHANG)==s){int d=w3_disarm(f,"stall-refused");return d?d:8;}
        if(now_ms()-entered>120000){
            dprintf(2,"W3_NO_RESET elapsed_ms=%llu\n",(unsigned long long)(now_ms()-last_ping));
            int d=w3_disarm(f,"no-reset");return d?d:9;
        }
        struct timespec t={0,200000000};nanosleep(&t,NULL);
    }
}
static int w12_session(void)
{
    deadline=120000;
    board_station();
    if(!acquire_route()){dprintf(2,"W12_SWITCH_PERMISSION_DENIED\n");return 10;}
    w12_route_authorized=1;
    dprintf(2,"W12_SWITCH_PERMISSION_ACCEPTED\n");
#ifdef BACKUP_VM
    if(ncm_fixture())return 11;
#else
    if(now_ms()>=119000)return 11;
    mx_begin();if(usb())return 11;
#endif
    int c=accept_peer("usb0"),pair[2];
    if(c<0 || socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair))return 12;
#ifndef BACKUP_VM
    if(mx.fd>=0 && close(mx.fd))return 12;
#endif
    unsigned char route[832]={0};
#ifdef BACKUP_VM
    route[0]=2;route[4]=1;
#else
    _Static_assert(sizeof(route)==MX_RECORD_SIZE,"USB route size");
    mx_fill(route);
#endif
    int tls=fork();
    if(!tls){
        close(pair[0]);int a=fcntl(c,F_DUPFD_CLOEXEC,10),b=fcntl(pair[1],F_DUPFD_CLOEXEC,10);
        if(a<0 || b<0 || dup2(a,3)<0 || dup2(b,4)<0 || close_range(5,UINT_MAX,0) || drop())_exit(31);
        execl("/transport","transport",NULL);_exit(32);
    }
    close(c);close(pair[1]);if(tls<0)return 13;
    int rc=send(pair[0],route,sizeof(route),MSG_NOSIGNAL)==sizeof(route) ? exercise(pair[0]) : 1;close(pair[0]);
    int st; if(waitpid(tls,&st,0)!=tls || !WIFEXITED(st) || WEXITSTATUS(st)!=0)return rc?rc:14;
    return rc;
}

int main(void)
{
    if(getpid()!=1)return 91;
    signal(SIGPIPE,SIG_IGN);
    if(mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL) ||
       mount("proc","/proc","proc",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL) ||
       mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL))park(errno);
#ifdef BACKUP_VM
    int cons=open("/dev/ttyAMA0",O_RDWR);
#else
    int cons=open("/dev/console",O_RDWR);
#endif
    if(cons<0)park(errno);
    for(int i=0;i<3;i++)if(dup2(cons,i)<0)park(errno);
    if(cons>2)close(cons);
    int cmd[2];if(pipe2(cmd,O_CLOEXEC))park(errno);
    pid_t owner=fork();
    if(owner==0){close(cmd[1]);timer_owner(cmd[0]);_exit(72);}
    if(owner<0)park(errno);
    close(cmd[0]);deadline=120000;
    while (!recovery_platform_ready() && now_ms()<110000) usleep(25000);
    if (!recovery_platform_ready() || now_ms()>=110000)park(ENODEV);
    pid_t service=fork();
    if (!service) {
        close(cmd[1]);
        if (setpgid(0,0)) _exit(89);
        _exit(w12_session());
    }
    if(service<0)park(errno);
    int pg=setpgid(service,service);
    if(pg && errno!=EACCES && errno!=ESRCH)park(errno);
    siginfo_t status={0};
    int rc=90;
    while(now_ms()<SERVICE_END){
        if(waitid(P_PID,(id_t)service,&status,WEXITED|WNOHANG|WNOWAIT))break;
        if(status.si_pid==service){if(status.si_code==CLD_EXITED)rc=status.si_status;break;}
        usleep(25000);
    }
    /* Keep the leader unreaped until its group is settled. The separate
     * Download child survives a blocked service, transport or UFS worker. */
    if(kill(-service,SIGKILL) && errno!=ESRCH)park(errno);
    if(waitpid(service,NULL,0)!=service)park(errno);
    dprintf(2,"BACKUP_SESSION result=%d boottime_ms=%llu\n",rc,(unsigned long long)now_ms());
    if(now_ms()<SERVICE_END){ssize_t ignored=write(cmd[1],"R",1);(void)ignored;}
    close(cmd[1]);park(rc);
}

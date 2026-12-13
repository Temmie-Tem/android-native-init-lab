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

#ifndef BACKUP_VM
static void usb_tick(void);
#endif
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
            if(tick<deadline && deadline-tick>=MX_TICK_GUARD_MS)usb_tick();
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
#ifndef BACKUP_VM
/* W3U1 is a bounded one-way observation. Reuse the nonblocking 46-byte
 * envelope. No new hardware access, ACK, retry, or authorization. */
static struct apt_peer usb_peer;
static unsigned usb_sent;
static void usb_note(unsigned event, unsigned code)
{
    if(usb_sent & (1U<<event))return;
    usb_sent |= 1U<<event;
    int saved=errno;
    uint8_t body[46]={4,'W','3','U','1',event};
    apt_w64(body+6,now_ms());
    apt_w32(body+14,code);
    apt_w32(body+18,mx.adapter_errno);
    apt_w32(body+22,mx.io_errors);
    apt_w32(body+26,mx.write_ms);
    body[30]=mx.adapter_status;body[31]=mx.have_last;
    body[32]=mx.gate;body[33]=mx.udc;body[34]=mx.ic_changed;
    body[35]=mx.route_writes;body[36]=mx.write_status;body[37]=mx.write_echo;
    body[38]=mx.prewrite_ctrl1;body[39]=mx.last_bc;body[40]=mx.last_cc0;
    body[41]=mx.last_st1;body[42]=mx.begin_bc;body[43]=mx.begin_cc0;
    body[44]=mx.commands;body[45]=mx.writes_rejected;
    (void)apt_call(&usb_peer,5,body,sizeof body,NULL,0,0);
    errno=saved;
}

static void usb_tick(void)
{
    mx_tick();
    usb_note(6,0);
    if(mx.gate!=MX_GATE_PENDING)usb_note(7,0);
    if(mx.ic_changed || mx.udc!=MX_UDC_NOT_ATTACHED)usb_note(8,0);
}
#endif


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
#ifndef BACKUP_VM
    usb_peer=peer;
#endif
    for(unsigned n=1;;n++){
        uint64_t start=now_ms();
        if(start>=105000)return 0;
        unsigned char reply=0,body[41]={1};
        apt_w64(body+1,start);apt_sha("W12/USB-route/1",15,body+9);
        int err=apt_call(&peer,5,body,sizeof(body),&reply,1,3);
        dprintf(2,"W12_SWITCH_ATTEMPT n=%u err=%d reply=%c guest_ms=%llu\n",n,err,
                err?'-':(reply=='R'||reply=='D'?reply:'?'),(unsigned long long)start);
        if(!err){
            int accepted=reply=='R' && now_ms()<119000;
#ifndef BACKUP_VM
            usb_note(accepted?3:2,reply);
#endif
            return accepted;
        }
#ifndef BACKUP_VM
        usb_note(1,err);
#endif
        struct timespec pause={1,0};while(nanosleep(&pause,&pause)<0 && errno==EINTR){}
    }
}
/* W12DIAG1: local fixed-size records relayed on the existing authenticated USB
 * connection. Never wait for logging while armed. There is no diagnostic ACK. */
enum stage { PERMIT=1, REG_LOAD, REG_RESULT, BEFORE_DRIVER, DRIVER_LOAD, DEVICE,
             BEFORE_OPEN, OPENED, IDENTITY, TIMEOUT32, PING, ACTIVE, MAGIC,
             CLOSED, DISABLED, STABLE, W3_CHILD, W3_PENDING };
struct observation {
    unsigned char type,stage,step,ok;
    uint32_t error;
    uint64_t start,end;
    char raw[168];
};
_Static_assert(sizeof(struct observation)==192 && __BYTE_ORDER__==__ORDER_LITTLE_ENDIAN__, "diag ABI");

static int observe(int ctl, int stage, int step, int ok, int error,
                   uint64_t start, uint64_t end, const char *raw)
{
    struct observation o={0xfe,stage,step,!!ok,error,start,end,{0}};
    if(raw)snprintf(o.raw,sizeof o.raw,"%s",raw);
    if(send(ctl,&o,sizeof o,MSG_NOSIGNAL|MSG_DONTWAIT)!=sizeof o){
        shutdown(ctl,SHUT_WR);
        return 0;
    }
    return ok;
}
static int parameter(const char *path, char *buf, size_t size)
{
    int f=open(path,O_RDONLY|O_CLOEXEC);
    if(f<0)return errno;
    ssize_t n=read(f,buf,size-1);
    int e=errno;close(f);
    if(n<=0 || n==(ssize_t)size-1 || buf[n-1]!='\n')return n<0?e:EIO;
    buf[n-1]=0;
    return 0;
}
#define REG_PARAM "/sys/module/g0q_wdt_lifecycle/parameters/"
static int registration(int ctl)
{
    char raw[168]={0};
    uint64_t start=now_ms();
    int err=parameter(REG_PARAM "result",raw,sizeof raw);
    static const char prefix[]="WREG2 REGISTERED uids=ff states=ff uid=19bd54bd,b37571b,946f609b,54539de6 pre=0,0,";
    int ok=!err && !strncmp(raw,prefix,sizeof prefix-1);
    return observe(ctl,REG_RESULT,0,ok,err,start,now_ms(),raw);
}
/* The bound FYG8 driver programs equal 32000 ms bark/bite. Bit 31 then
 * identifies a pending bite even immediately after a successful ping. It can
 * also appear after a bark. Bound the whole interval from open / previous
 * ping and require both a new successful ping and a fresh STATUS sample. */
static int in_window(uint64_t previous, uint64_t now)
{
    return now<SERVICE_END && now>=previous && now-previous<15000;
}
static int read_state(int ctl, int stage, int step, uint64_t previous, uint64_t ping)
{
    char raw[168]={0},tail;
    unsigned long ret,flags,age,extra;
    uint64_t start=now_ms();
    int err=parameter(REG_PARAM "status",raw,sizeof raw);
    uint64_t end=now_ms();
    int ok=!err && sscanf(raw,"%lu %lu %lu %lu%c",&ret,&flags,&age,&extra,&tail)==4 && ret==0;
    if(stage==ACTIVE) {
        ok=ok && in_window(previous,end) && ping<=start && start<=end && end-ping<1000 &&
           age<1000 && (flags==1 || flags==0x80000001UL);
    } else ok=ok && flags==0;
    return observe(ctl,stage,step,ok,err,start,end,raw);
}
static int load_once(const char *name)
{
    int f=open(name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(f<0)return -1;
    int rc=syscall(SYS_finit_module,f,"",0),err=errno;close(f);errno=err;return rc;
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
/* Parent keeps the only watchdog reference through the stall. The child
 * drops its copy before entry so a fallback close can actually release it. */
static int w3_disarm(int f,const char *why)
{
    int magic=write(f,"V",1)==1;
    int closed=close(f)==0;
    char raw[168]={0},tail;
    unsigned long ret,flags,age,extra;
    int disabled=!parameter(REG_PARAM "status",raw,sizeof raw) &&
        sscanf(raw,"%lu %lu %lu %lu%c",&ret,&flags,&age,&extra,&tail)==4 && !ret && !flags;
    if(!magic || !closed || !disabled){dprintf(2,"W3_DISARM_UNCERTAIN %s\n",why);return 4;}
    dprintf(2,"W3_DISARMED %s\n",why);return 0;
}

static int exercise(int ctl)
{
    struct pollfd p={ctl,POLLIN,0};
    if(poll(&p,1,16000)<=0 || nextbyte(ctl,'A') || !continued(ctl,0)){
        dprintf(2,"W12_BEFORE_OPEN_SKIP\n");return 1;
    }
    cpu_set_t own;CPU_ZERO(&own);CPU_SET(0,&own);
    if(get_nprocs()!=8 || sched_setaffinity(0,sizeof own,&own) || sched_getcpu()!=0)return 2;
    if(access("/proc/sys/kernel/watchdog",F_OK)==0 || errno!=ENOENT)return 2;
    uint64_t t=now_ms();
    if(t>=SERVICE_END || !observe(ctl,PERMIT,0,1,0,t,t,NULL))return 1;
    int rc=load_once("/reg.ko"),err=errno;
    if(!observe(ctl,REG_LOAD,0,!rc,rc?err:0,t,now_ms(),NULL) || !registration(ctl) ||
       !read_state(ctl,BEFORE_DRIVER,0,0,0))return 2;
    t=now_ms();
    if(t>=SERVICE_END)return 2;
    rc=load_once("/driver.ko");err=errno;
    if(!observe(ctl,DRIVER_LOAD,0,!rc,rc?err:0,t,now_ms(),NULL))return 2;
    t=now_ms();
    int match=check_device();
    if(!observe(ctl,DEVICE,0,match,0,t,now_ms(),NULL) || !read_state(ctl,BEFORE_OPEN,0,0,0))return 2;
    uint64_t previous=now_ms();
    if(previous>=SERVICE_END)return 3;
    int f=open("/dev/watchdog0",O_WRONLY|O_CLOEXEC);err=errno;
    int ok=observe(ctl,OPENED,0,f>=0,f<0?err:0,previous,now_ms(),NULL);
    if(f<0)return 3;
    /* All aborts after a successful open attempt magic close and release. */
    struct watchdog_info info={0};
    int timeout=0,unused=0;
    if(ok){
        t=now_ms();
        rc=ioctl(f,WDIOC_GETSUPPORT,&info);err=errno;
        ok=observe(ctl,IDENTITY,0,!rc && !strcmp((char *)info.identity,"Gunyah Watchdog") &&
                   (info.options&WDIOF_MAGICCLOSE),rc?err:0,t,now_ms(),NULL);
    }
    if(ok){
        char value[32];
        t=now_ms();
        rc=ioctl(f,WDIOC_GETTIMEOUT,&timeout);err=errno;
        snprintf(value,sizeof value,"%d",timeout);
        ok=observe(ctl,TIMEOUT32,0,!rc && timeout==32,rc?err:0,t,now_ms(),value);
    }
    for(int i=0;i<W3_PINGS && ok;i++){
        if(i){
            struct timespec wait={5,0};
            while(nanosleep(&wait,&wait)<0 && errno==EINTR){}
            if(!in_window(previous,now_ms()) || !continued(ctl,i)){ok=0;break;}
        }
        t=now_ms();
        if(!in_window(previous,t)){ok=0;break;}
        rc=ioctl(f,WDIOC_KEEPALIVE,&unused);err=errno;
        ok=observe(ctl,PING,i,!rc,rc?err:0,t,now_ms(),NULL) &&
           read_state(ctl,ACTIVE,i,previous,t);
        previous=t;
    }
    if(!ok){int d=w3_disarm(f,"progress");return d?d:5;}
    uint64_t last_ping=previous;
    unsigned char marker='S';
    if(send(ctl,&marker,1,MSG_NOSIGNAL)!=1 || poll(&p,1,6000)<=0 || nextbyte(ctl,'K')){
        int d=w3_disarm(f,"marker");return d?d:7;
    }
    /* The same fresh last ping must still cover the acknowledged handoff.
     * There is no extra ping or second permit after the marker. */
    if(!read_state(ctl,ACTIVE,W3_PINGS-1,last_ping,last_ping) || get_nprocs()!=8){
        int d=w3_disarm(f,"status");return d?d:7;
    }
    const int victim=7;
    pid_t s=fork();
    if(!s){
        if(close(f))_exit(90);
        cpu_set_t one;CPU_ZERO(&one);CPU_SET(victim,&one);
        if(sched_setaffinity(0,sizeof one,&one) || sched_getcpu()!=victim)_exit(91);
        int m=open("/stall.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        if(m<0)_exit(92);
        uint64_t ready=now_ms();
        if(!in_window(last_ping,ready) || ready-last_ping>=1000 ||
           !observe(ctl,W3_CHILD,victim,1,0,ready,ready,NULL))_exit(94);
        if(now_ms()-last_ping>=1000)_exit(95);
        syscall(SYS_finit_module,m,"arm=W3-IRQOFF-STALL-ONE-CPU",0);
        _exit(93);
    }
    if(s<0){int d=w3_disarm(f,"fork");return d?d:8;}
    /* Only evidence of a pending child, never proof of the reset cause.
     * Failure to relay this evidence cannot turn into a new watchdog action. */
    uint64_t entered=now_ms();
    int reported=0;
    for(;;){
        int st;
        pid_t rc=waitpid(s,&st,WNOHANG);
        if(rc<0 && errno==EINTR)continue;
        if(rc!=0){int d=w3_disarm(f,"stall-refused");return d?d:8;}
        uint64_t now=now_ms();
        if(now-entered>=120000){
            int d=w3_disarm(f,"no-reset");return d?d:9;
        }
        if(!reported && now-entered>=2000){
            reported=1;
            if(observe(ctl,W3_PENDING,victim,1,0,now,now,NULL))
                send(ctl,"E",1,MSG_NOSIGNAL|MSG_DONTWAIT);
        }
        struct timespec wait={0,200000000};nanosleep(&wait,NULL);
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
    mx_begin();
    usb_note(4,0);
    int usb_error=usb();
    usb_note(5,usb_error);
    if(usb_error)return 11;
#endif
    int c=accept_peer("usb0"),pair[2];
#ifndef BACKUP_VM
    usb_note(9,c>=0?0:now_ms()>=120000?2:1);
#endif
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

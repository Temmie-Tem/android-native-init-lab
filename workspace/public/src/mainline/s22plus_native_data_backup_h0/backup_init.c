/* RAM-only bootstrap. Generated board.inc contains the retained USB route and
 * Download platform predicates. Neither the TLS handler nor reader can reset. */
#define _GNU_SOURCE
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
#include "board.inc"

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

/* Fixed little-endian ARM64 local record. The unprivileged transport signs
 * it for this authenticated session and confirms the TLS write locally. */
enum prep_stage { GO_RECEIVED=1, MODULE_START, MODULE_RESULT, PARTITION_RESULT };
enum prep_reason { READY, MOD_OPEN, MOD_LOAD, MOD_CLOSE, RECEIPT_TIMEOUT,
                   RECEIPT_FORMAT, NODE_CREATE, NODE_OPEN, NODE_IOCTL,
                   NODE_GEOMETRY, WRITE_GATE };
struct prep_event {
    uint32_t stage, reason;
    uint64_t boot_ms;
    int32_t error, report_error, worker_rc, worker_step;
};
_Static_assert(sizeof(struct prep_event)==32,"media preparation wire size");

static int report_prep(int ctl, struct prep_event event)
{
    event.boot_ms=now_ms();
    if(event.boot_ms>=SERVICE_END)return -1;
    if(send(ctl,&event,sizeof(event),MSG_NOSIGNAL)!=(ssize_t)sizeof(event))return -1;
    return nextbyte(ctl,'K');
}

static int load_media_module(int ctl, const char *mod)
{
    if(report_prep(ctl,(struct prep_event){.stage=MODULE_START}))return -1;
    struct prep_event e={.stage=MODULE_RESULT};
    int f=open(mod,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if(f<0){e.reason=MOD_OPEN;e.error=errno;}
    else {
        if(syscall(SYS_finit_module,f,"",0)){e.reason=MOD_LOAD;e.error=errno;}
        if(close(f) && !e.error){e.reason=MOD_CLOSE;e.error=errno;}
    }
#ifndef BACKUP_VM
    if(!e.error){
        char buf[4096];size_t size=0;unsigned tag=0;
        e.report_error=read_small("/sys/module/g0q_ml030/parameters/result",buf,sizeof(buf)-1,&size);
        if(!e.report_error){
            int rc=0,step=0;
            buf[size]=0;
            if(sscanf(buf,"%d %d %u",&rc,&step,&tag)!=3 || tag!=0xf0700000U ||
               rc>0 || rc < -4095 || step<0 || step>12)e.report_error=EPROTO;
            else {e.worker_rc=rc;e.worker_step=step;}
        }
    }
#endif
    int sent=report_prep(ctl,e);
    return sent || e.error ? -1 : 0;
}

static int gate(char *buf,size_t *size);

static int admit_media(int ctl)
{
#ifdef BACKUP_VM
    const char *mod="/disk.ko", *node="/dev/vda";
#else
    const char *mod="/g0q_ml030.ko", *node="/dev/s22-backup";
    if(now_ms()<60000) {
        struct timespec start={60,0};
        while(clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&start,NULL)==EINTR) {}
    }
#endif
    if(load_media_module(ctl,mod))return -1;
    struct prep_event e={.stage=PARTITION_RESULT};
    int fd=-1,err=0;
#ifndef BACKUP_VM
    char text[40];size_t n=0;unsigned maj,min;int length=-1;
    while((err=read_small("/sys/module/g0q_ml030/parameters/backup_partition",text,sizeof(text)-1,&n))){
        if(now_ms()>=300000){e.reason=RECEIPT_TIMEOUT;e.error=err;goto finish;}
        usleep(50000);
    }
    text[n]=0;
    if(sscanf(text,"%u:%u%n",&maj,&min,&length)!=2 || length<0 || n!=(size_t)length+1 ||
       text[length]!='\n' || !maj){e.reason=RECEIPT_FORMAT;e.error=EPROTO;goto finish;}
    if(mknod(node,S_IFBLK|0400,makedev(maj,min))){e.reason=NODE_CREATE;e.error=errno;goto finish;}
#else
    (void)err;
    for(int i=0;i<100 && access(node,F_OK);i++)usleep(50000);
#endif
    fd=open(node,O_RDONLY|O_EXCL|O_DIRECT|O_NOFOLLOW|O_CLOEXEC);
    if(fd<0){e.reason=NODE_OPEN;e.error=errno;goto finish;}
    unsigned long long bytes=0;int ro=0,logical=0;char sample[256];size_t size=0;
    if(ioctl(fd,BLKROGET,&ro) || ioctl(fd,BLKSSZGET,&logical) || ioctl(fd,BLKGETSIZE64,&bytes)){
        e.reason=NODE_IOCTL;e.error=errno;goto finish;
    }
    if(ro!=1 || logical!=4096 || bytes!=205576470528ULL){e.reason=NODE_GEOMETRY;e.error=ENODEV;goto finish;}
    if(gate(sample,&size)){e.reason=WRITE_GATE;e.error=EPROTO;}
finish:
    if(report_prep(ctl,e) || e.error){if(fd>=0)close(fd);return -1;}
    return fd;
}
static int gate(char *buf,size_t *size)
{
#ifdef BACKUP_VM
    const char *path="/sys/class/block/vda/stat";
    char stats[512];size_t n=0;
    if(read_small(path,stats,sizeof(stats)-1,&n))return -1;
    stats[n]=0; unsigned long long r[7];
    if(sscanf(stats,"%llu%llu%llu%llu%llu%llu%llu",&r[0],&r[1],&r[2],&r[3],&r[4],&r[5],&r[6])!=7 ||
       r[4] || r[6])return -1;
    memcpy(buf,"virtio-ro-zero-writes",21);*size=21;return 0;
#else
    if(read_small("/sys/module/g0q_ml030/parameters/handoff_final_gate",buf,255,size))return -1;
    const char prefix[]="g0q-final-gate-v1 ";
    if(*size!=sizeof(prefix)-1+26*9 || memcmp(buf,prefix,sizeof(prefix)-1))return -1;
    const char *p=buf+sizeof(prefix)-1;
    if(memcmp(p,"00000000",8))return -1;
    for(unsigned i=0;i<26;i++,p+=9) {
        for(unsigned j=0;j<8;j++)
            if(!((p[j]>='0' && p[j]<='9')||(p[j]>='a' && p[j]<='f')))return -1;
        if(p[8]!=(i==25?'\n':' '))return -1;
    }
    return 0;
#endif
}
static int child_done(pid_t child)
{
    int status;
    return waitpid(child,&status,0)==child && WIFEXITED(status) && WEXITSTATUS(status)==0 ? 0 : -1;
}
static void start_tls(int client,int ctl,int payload)
{
    int src[]={client,ctl,payload}, copies[3];
    for(int i=0;i<3;i++)if((copies[i]=fcntl(src[i],F_DUPFD_CLOEXEC,16))<0)_exit(30);
    for(int i=0;i<3;i++)if(dup2(copies[i],3+i)<0)_exit(31);
    if(syscall(SYS_close_range,6U,~0U,0) || drop())_exit(32);
    execl("/transport","transport",NULL);_exit(33);
}
#ifdef BACKUP_NCM_MODEL
#include "ncm_model.h"
#endif
static int session(void)
{
#ifdef BACKUP_NCM_MODEL
    if(ncm_fixture())return 11;
    const char *iface="usb0";
#elif defined(BACKUP_VM)
    if(network("eth0"))return 11;
    const char *iface="eth0";
#else
    /* Arm recovery first. Observe the retained board before binding NCM. */
    if(now_ms()>=deadline-1000)return 11;
    mx_begin();
    if(usb())return 11;
    const char *iface="usb0";
#endif
    int c=accept_peer(iface),ctl[2],data[2];
    if(c<0 || socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,ctl) || pipe2(data,O_CLOEXEC))return 12;
    uint8_t route[832]={0};
#ifndef BACKUP_VM
    /* Use accumulated records only. End bus access before TLS or media. */
    _Static_assert(sizeof(route)==MX_RECORD_SIZE,"route receipt size");
    mx_fill(route);
    if(mx.fd>=0 && close(mx.fd))return 12;
#else
    /* Model has no MAX77705; report its absent adapter. */
    route[0]=2;route[4]=1;
#endif
    pid_t tls=fork();
    if(tls==0)start_tls(c,ctl[1],data[0]);
    if(tls<0)return 13;
    close(c);close(ctl[1]);close(data[0]);
    unsigned char timing[8];uint64_t rate=0;
    if(send(ctl[0],route,sizeof(route),MSG_NOSIGNAL)!=(ssize_t)sizeof(route))return 14;
    if(nextbyte(ctl[0],'A') || recv(ctl[0],timing,8,MSG_WAITALL)!=8)return 14;
    for(unsigned i=0;i<8;i++)rate=(rate<<8)|timing[i];
    if(!rate || rate>(1ULL<<32))return 14;
    if(report_prep(ctl[0],(struct prep_event){.stage=GO_RECEIVED}))return 14;
    int fd=admit_media(ctl[0]);char sample[256];size_t n=0;
    if(fd<0)return 15;
    int id=open("/identity/uuid",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    unsigned char uuid[16];
    if(id<0 || read(id,uuid,16)!=16 || close(id))return 16;
    pid_t worker=fork();
    if(worker==0){
        if(dup2(data[1],1)<0 || dup2(fd,3)<0 || syscall(SYS_close_range,4U,~0U,0) || drop())_exit(34);
        _exit(backup_pass_budget(3,uuid,1,SERVICE_END,rate) || backup_pass_budget(3,uuid,2,SERVICE_END,rate));
    }
    if(worker<0)return 17;
    close(data[1]);if(child_done(worker))return 18;
    int ro=0;
    if(now_ms()>=SERVICE_END || ioctl(fd,BLKROGET,&ro) || ro!=1 || close(fd) || gate(sample,&n))return 19;
    unsigned char length=n;
    if(write(ctl[0],&length,1)!=1 || write(ctl[0],sample,n)!=(ssize_t)n ||
       nextbyte(ctl[0],'C') || child_done(tls)) return 20;
    return 0;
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
        _exit(session());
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

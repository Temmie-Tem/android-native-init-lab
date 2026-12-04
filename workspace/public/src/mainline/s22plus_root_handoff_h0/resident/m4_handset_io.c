/* The build provides the pinned board, USB peer and partition-receipt readers
 * from the qualified FYG8 donor. Keep all live sysfs paths fixed. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <endian.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/fs.h>
#include <linux/reboot.h>
#include <net/if.h>
#include <poll.h>
#include <signal.h>
#include <stddef.h>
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
#include <sys/timerfd.h>
#include <sys/un.h>
#include <sched.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "board.inc"
#include "m4_donor_peer.inc"
#include "m4_partition.inc"
#include "m4_handset_io.h"
#include "../../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"

#define CONTROL "/sys/module/g0q_ml030/parameters/m4_control"
#define NODE "/handoff-part"
#define BYTES 205576470528ULL

/* Created in the RAM-only /control directory before USB or storage. */
#define RETURN_SOCKET "/control/return"
#ifdef M4_READBACK_ONLY
#include "m4_readback_binding.h"
#endif
#define M4_FALLBACK_MS 550000ULL
#define M4_LAST_RESET_MS 555000ULL

static int return_message(const char *dir,char command)
{
    if (getpid()!=1) return EPERM;
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    if (snprintf(addr.sun_path,sizeof(addr.sun_path),"%s/return",dir)>=(int)sizeof(addr.sun_path)) return ENAMETOOLONG;
    int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC,0);
    if (fd<0) return errno;
    int rc=sendto(fd,&command,1,MSG_NOSIGNAL,(struct sockaddr *)&addr,sizeof(addr))==1?0:errno;
    close(fd);
    return rc;
}

/* One reset owner per guest boot. Its namespace retains the platform sysfs
 * view when installed PID 1 later moves mounts and releases the Debian disk. */
static void return_owner(int ready_fd)
{
    if (unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)) _exit(70);
    sigset_t blocked;
    sigfillset(&blocked);
    if (sigprocmask(SIG_SETMASK,&blocked,NULL)) _exit(71);
    int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path=RETURN_SOCKET};
    int one=1,timer=timerfd_create(CLOCK_BOOTTIME,TFD_CLOEXEC);
    struct itimerspec when={.it_value={.tv_sec=M4_FALLBACK_MS/1000}};
    if (fd<0 || timer<0 || setsockopt(fd,SOL_SOCKET,SO_PASSCRED,&one,sizeof(one)) ||
        bind(fd,(struct sockaddr *)&addr,sizeof(addr)) || timerfd_settime(timer,TFD_TIMER_ABSTIME,&when,NULL) ||
        write(ready_fd,"Y",1)!=1) _exit(72);
    close(ready_fd);
    char phase=0;
    int normal=0;
    while (now_ms()<M4_FALLBACK_MS) {
        struct pollfd pollers[]={{timer,POLLIN,0},{fd,POLLIN,0}};
        int rc=poll(pollers,2,-1);
        if (rc<0 && errno==EINTR) continue;
        if (rc<=0 || pollers[0].revents || now_ms()>=M4_FALLBACK_MS) break;
        if (!(pollers[1].revents&POLLIN)) break;
        char command=0;
        struct iovec v={.iov_base=&command,.iov_len=1};
        union { struct cmsghdr aligned; char bytes[CMSG_SPACE(sizeof(struct ucred))]; } u={0};
        struct msghdr m={.msg_iov=&v,.msg_iovlen=1,.msg_control=u.bytes,.msg_controllen=sizeof(u.bytes)};
        ssize_t n=recvmsg(fd,&m,MSG_DONTWAIT);
        if (n!=1 || m.msg_flags&(MSG_TRUNC|MSG_CTRUNC)) continue;
        struct cmsghdr *c=CMSG_FIRSTHDR(&m);
        if (!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_CREDENTIALS ||
            c->cmsg_len!=CMSG_LEN(sizeof(struct ucred))) continue;
        struct ucred who;memcpy(&who,CMSG_DATA(c),sizeof(who));
        if (who.pid!=1 || who.uid!=0) continue;
        if (!phase && (command=='A' || command=='B')) { phase=command;continue; }
#ifndef M4_READBACK_ONLY
        normal=(phase=='A' && command=='N');
#endif
        break;
    }
    close(fd);close(timer);
    if (now_ms()>=M4_LAST_RESET_MS || !recovery_platform_ready() || now_ms()>=M4_LAST_RESET_MS) _exit(73);
    if (now_ms()>=M4_FALLBACK_MS) normal=0;
    syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,
            normal?LINUX_REBOOT_CMD_RESTART:LINUX_REBOOT_CMD_RESTART2,normal?NULL:"download");
    _exit(74);
}

static int return_armed;
int m4_start_return_owner(void)
{
    struct stat st;
    if (getpid()!=1 || return_armed || now_ms()>=M4_FALLBACK_MS) return EPERM;
    if (lstat("/control",&st) || !S_ISDIR(st.st_mode) || (st.st_mode&07777)!=0700 || st.st_uid!=0) return EACCES;
    int ready[2];if (pipe2(ready,O_CLOEXEC)) return errno;
    pid_t child=fork();
    if (!child) { close(ready[0]);return_owner(ready[1]);_exit(75); }
    int e=child<0?errno:0;close(ready[1]);
    if (!e) {
        struct pollfd f={ready[0],POLLIN,0};char v=0;
        if (poll(&f,1,3000)!=1 || read(ready[0],&v,1)!=1 || v!='Y') e=EIO;
    }
    close(ready[0]);
    /* Never fork a replacement after an uncertain startup. */
    return_armed=e?-1:1;
    return e;
}

int m4_request_end(const char *control_dir, char action)
{
#ifdef M4_READBACK_ONLY
    if (action!='D') return EPERM;
#endif
    if (action!='D' && action!='N') return EINVAL;
    return return_message(control_dir,action);
}

static int open_bound, seal_used;
#ifndef M4_READBACK_ONLY
static int permit_used;
#endif
static dev_t bound_dev;

static void hex32(const uint8_t bytes[32], char out[65])
{
    static const char hex[]="0123456789abcdef";
    for (size_t i=0;i<32;i++) {
        out[2*i]=hex[bytes[i]>>4];
        out[2*i+1]=hex[bytes[i]&15];
    }
    out[64]=0;
}

static int unhex32(const char *str,uint8_t out[32])
{
    if (strlen(str)!=64) return EPROTO;
    for (size_t i=0;i<64;i++) {
        char c=str[i];
        unsigned n;
        if (c>='0' && c<='9') n=c-'0';
        else if (c>='a' && c<='f') n=c-'a'+10;
        else return EPROTO;
        if (i%2) out[i/2]|=n;
        else out[i/2]=n<<4;
    }
    return 0;
}

static int observation(int fd, dev_t dev, uint8_t digest[32])
{
    struct stat st;
    int ro, size;
    uint64_t bytes;
    _Alignas(4096) uint8_t page[4096];
    struct s22plus_max77705_runtime_sha256 hash;
    if (fstat(fd,&st) || !S_ISBLK(st.st_mode) || st.st_rdev!=dev ||
        ioctl(fd,BLKROGET,&ro) || ro!=1 || ioctl(fd,BLKSSZGET,&size) || size!=4096 ||
        ioctl(fd,BLKGETSIZE64,&bytes) || bytes!=BYTES) return ESTALE;
    if (pread(fd,page,sizeof(page),0)!=sizeof(page)) return EIO;
    if (page[1080]!=0x53 || page[1081]!=0xef || page[1082]!=1 || page[1083] || (page[1120]&4)) return EUCLEAN;
    s22plus_max77705_runtime_sha256_init(&hash);
    s22plus_max77705_runtime_sha256_update(&hash,page,sizeof(page));
    s22plus_max77705_runtime_sha256_final(&hash,digest);
    return 0;
}

int m4_usb_peer(uint8_t route[832])
{
    if (getpid()!=1 || return_armed!=1 || !route) return -1;
    deadline=120000;
    while (!recovery_platform_ready() && now_ms()<110000) usleep(25000);
    if (!recovery_platform_ready() || now_ms()>=110000) return -1;
    mx_begin();
    if (usb()) return -1;
    int peer=accept_peer("usb0");
    if (peer<0) return -1;
    _Static_assert(MX_RECORD_SIZE==832,"USB route ABI");
    mx_fill(route);
    if ((mx.fd>=0 && close(mx.fd)) || chdir("/")) { close(peer); return -1; }
    return peer;
}

int m4_load_partition(char phase, const uint8_t expected[32], int *result)
{
    char hash[65], arg[80];
    int e;
    if (!expected || !result || getpid()!=1 || open_bound || (phase!='A' && phase!='B')) return EINVAL;
    *result=-1;
    hex32(expected,hash);
#ifdef M4_READBACK_ONLY
    if (phase!='B' || memcmp(expected,m4_readback_fields+33,32)) return EPERM;
    snprintf(arg,sizeof(arg),"m4_phase=B:%s",hash);
#else
    if (phase=='A') strcpy(arg,"m4_phase=A");
    else snprintf(arg,sizeof(arg),"m4_phase=B:%s",hash);
#endif
    struct timespec floor={.tv_sec=60};
    do { e=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&floor,NULL); } while(e==EINTR);
    if (e || now_ms()>=495000) return ETIMEDOUT;
    int module=open("/g0q_ml030.ko",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if (module<0) return errno;
    open_bound=1;
    e=syscall(SYS_finit_module,module,arg,0) ? errno : 0;
    if (close(module) && !e) e=errno;
    if (e) return e;
    dev_t dev;
    e=physical_partition(&dev);
    if (e) return e;
    if (mknod(NODE,S_IFBLK|0400,dev)) return errno;
    int fd=open(NODE,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_DIRECT);
    if (fd<0) return errno;
    uint8_t actual[32];
    e=observation(fd,dev,actual);
    if (!e && memcmp(actual,expected,32)) e=ESTALE;
    if (!e && now_ms()>=495000) e=ETIMEDOUT;
    if (e) { close(fd); return e; }
    bound_dev=dev; *result=fd;
    return 0;
}

int m4_begin_window(int fd, uint64_t until)
{
#ifdef M4_READBACK_ONLY
    (void)fd; (void)until;
    return EPERM;
#else
    char text[48];
    struct stat st;
    int ro;
    uint64_t now=now_ms();
    if (getpid()!=1 || !bound_dev || permit_used) return EPERM;
    permit_used=1;
    if (until<=now || until-now>60000 || until>=555000) return ETIMEDOUT;
    if (fstat(fd,&st) || !S_ISBLK(st.st_mode) || st.st_rdev!=bound_dev ||
        ioctl(fd,BLKROGET,&ro) || ro!=1) return ESTALE;
    snprintf(text,sizeof(text),"begin:%" PRIu64,until);
    int e=put(CONTROL,text);
    if (e) return e;
    if (ioctl(fd,BLKROGET,&ro) || ro || now_ms()>=until) return ESTALE;
    return 0;
#endif
}

/* Parse the kernel's canonical, bounded text, rejecting overlong integers
 * before converting them. This avoids scanf overflow on corrupted input. */
static int decimal(char **line, uint64_t limit, uint64_t *value)
{
    char *p=*line;
    if (*p<'0' || *p>'9' || (*p=='0' && p[1]!=' ')) return EPROTO;
    uint64_t n=0;
    while (*p>='0' && *p<='9') {
        unsigned d=*p++-'0';
        if (n>(limit-d)/10) return EOVERFLOW;
        n=10*n+d;
    }
    if (*p++!=' ') return EPROTO;
    *value=n; *line=p;
    return 0;
}

static int parse_closure(char *buf, size_t size, char phase, const uint8_t expected[32],
                         struct m4_media_closure *out)
{
    const char prefix[]="m4-sealed-v1 ";
    struct m4_media_closure result={0};
    uint64_t writes=0;
    if (size<sizeof(prefix) || memcmp(buf,prefix,sizeof(prefix)-1) ||
        buf[size-1]!='\n' || memchr(buf,0,size)) return EPROTO;
    buf[size-1]=0;
    char *p=buf+sizeof(prefix)-1;
    if (decimal(&p,554999,&result.released_ms) || !result.released_ms ||
        decimal(&p,UINT32_MAX,&writes) || decimal(&p,UINT64_MAX,&result.blocks) ||
        unhex32(p,result.digest)) return EPROTO;
    result.writes=writes;
    if (phase=='A') {
        if (!writes || result.blocks<writes) return EIO;
    } else if (phase!='B' || writes || result.blocks || memcmp(expected,result.digest,32)) return ESTALE;
    *out=result;
    return 0;
}

int m4_seal_partition(char phase, const uint8_t expected[32], struct m4_media_closure *closure)
{
    /* Executed from RAM PID 1 after an ordinary unmount. Kernel owns exclusive
     * reopen, gate closure, disk RO, full digest, counters and release time. */
    char buf[192];
    size_t size;
    if (getpid()!=1 || seal_used || !closure || !expected || (phase!='A' && phase!='B')) return EINVAL;
    seal_used=1;
    int e=put(CONTROL,"seal");
    if (e) return e;
    e=read_small(CONTROL,buf,sizeof(buf)-1,&size);
    if (e) return e;
    return parse_closure(buf,size,phase,expected,closure);
}

/* The independent Download owner and private shutdown listener are established
 * by RAM PID 1 before this entry point. No service or write permit is issued
 * here. Both phases finish with a verified, read-only partition descriptor. */
static int bounded_read(int fd, void *buf, size_t n, uint64_t end)
{
    size_t got=0;
    while (got<n) {
        uint64_t now=now_ms();
        if (now>=end) return ETIMEDOUT;
        struct pollfd event={.fd=fd,.events=POLLIN};
        int ready=poll(&event,1,(int)(end-now));
        if (ready<0 && errno==EINTR) continue;
        if (ready<0) return errno;
        if (!ready || now_ms()>=end) return ETIMEDOUT;
        if (!(event.revents&POLLIN)) return EPIPE;
        ssize_t k=recv(fd,(uint8_t *)buf+got,n-got,0);
        if (k<0 && errno==EINTR) continue;
        if (k<=0) return k<0?errno:EPIPE;
        got+=(size_t)k;
    }
    return 0;
}

static int lower_hex(const uint8_t *v, size_t n)
{
    for (size_t i=0;i<n;i++)
        if (!(v[i]>='0' && v[i]<='9') && !(v[i]>='a' && v[i]<='f')) return 0;
    return 1;
}

static int canonical_boot(const uint8_t boot[36])
{
    for (size_t i=0;i<36;i++) {
        if (i==8 || i==13 || i==18 || i==23) { if (boot[i]!='-') return 0; }
        else if (!lower_hex(boot+i,1)) return 0;
    }
    return 1;
}

static int selection(const uint8_t frame[275], const uint8_t boot[36], struct m4_handset_session *s)
{
    const uint8_t *fields=frame+108, *value=fields+65;
#ifdef M4_READBACK_ONLY
    if (memcmp(fields,m4_readback_fields,sizeof(m4_readback_fields))) return ESTALE;
#endif
    if (memcmp(frame,"M4MEDIA1",8) || memcmp(frame+72,boot,36) || !canonical_boot(boot) ||
        (fields[0]!='A' && fields[0]!='B') || !lower_hex(value,32) || value[32]!='-' ||
        !canonical_boot(value+33) || value[69]!='-' || !lower_hex(value+70,32)) return EPROTO;
    if (fields[0]=='A') {
        char nonce[65];
        hex32(frame+40,nonce);
        if (memcmp(value,nonce,32) || memcmp(value+33,boot,36)) return ESTALE;
    } else if (!memcmp(value+33,boot,36)) return ESTALE;
    s->phase=fields[0];
    memcpy(s->identity,fields+1,32);memcpy(s->expected,fields+33,32);
    memcpy(s->value,value,102);s->value[102]=0;
    return 0;
}

static int check_session_media(const struct m4_handset_session *s)
{
    _Alignas(4096) uint8_t page[4096];
    uint8_t identity[28], raw[32];
    char uuid[33];
    struct s22plus_max77705_runtime_sha256 hash;
    if (pread(s->disk,page,sizeof(page),0)!=sizeof(page)) return EIO;
    memcpy(identity,page+1128,16);
    uint64_t bytes=htobe64(BYTES);
    uint32_t logical=htobe32(4096);
    memcpy(identity+16,&bytes,8);memcpy(identity+24,&logical,4);
    s22plus_max77705_runtime_sha256_init(&hash);
    s22plus_max77705_runtime_sha256_update(&hash,identity,sizeof(identity));
    s22plus_max77705_runtime_sha256_final(&hash,raw);
    for(unsigned i=0;i<16;i++) snprintf(uuid+2*i,3,"%02x",identity[i]);
    return memcmp(raw,s->identity,32) || memcmp(uuid,s->value+70,32) ? ESTALE : 0;
}

int m4_start_media_session(int finish_listener, struct m4_handset_session *s)
{
    uint8_t route[832], frame[275], boot[38];
    size_t n=0;
    if (getpid()!=1 || !s || finish_listener<0) return EINVAL;
    memset(s,0,sizeof(*s));s->disk=s->parent=-1;
    int rc=read_small("/proc/sys/kernel/random/boot_id",boot,sizeof(boot),&n);
    if (rc || n!=37 || boot[36]!='\n' || !canonical_boot(boot)) return EPROTO;
    int client=m4_usb_peer(route);
    if (client<0) return ENOTCONN;
    int pair[2];
    if (socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair)) {rc=errno;close(client);return rc;}
    pid_t pid=fork();
    if (!pid) {
        int a=fcntl(client,F_DUPFD_CLOEXEC,16),b=fcntl(pair[1],F_DUPFD_CLOEXEC,16);
        int c=fcntl(finish_listener,F_DUPFD_CLOEXEC,16);
        if (a<0 || b<0 || c<0 || dup2(a,3)!=3 || dup2(b,4)!=4 || dup2(c,5)!=5 ||
            syscall(SYS_close_range,6U,~0U,0) || prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0) ||
            setgroups(0,NULL) || setgid(65534) || setuid(65534)) _exit(126);
        execl("/m4-control","m4-control",NULL);
        _exit(127);
    }
    rc=pid<0?errno:0;
    close(client);close(pair[1]);
    if (rc) {close(pair[0]);return rc;}
    s->tls_pid=pid;
    if (send(pair[0],route,sizeof(route),MSG_NOSIGNAL)!=(ssize_t)sizeof(route)) rc=EPIPE;
    if (!rc) rc=bounded_read(pair[0],frame,sizeof(frame),180000);
    if (!rc) rc=selection(frame,boot,s);
    if (!rc) rc=return_message("/control",s->phase);
    if (!rc) rc=m4_load_partition(s->phase,s->expected,&s->disk);
    if (!rc) rc=check_session_media(s);
    if (rc) {
        close(pair[0]);
        if (s->disk>=0) {close(s->disk);s->disk=-1;}
        /* The return owner remains independent. No second accept, module
         * load, or phase permit is possible on this execution path. */
        return rc;
    }
    s->parent=pair[0];
    return 0;
}

static int send_frame(int fd,const void *data,size_t size)
{
    /* One bounded local frame. A short send consumes the attempt. */
    ssize_t n=send(fd,data,size,MSG_NOSIGNAL|MSG_DONTWAIT);
    return n==(ssize_t)size?0:(n<0?errno:EIO);
}

int m4_await_service_permit(const struct m4_handset_session *s, uint64_t *until_ms)
{
    /* Caller has checked the protected tree. A must already have unmounted it. */
    if (getpid()!=1 || !s || !until_ms || !bound_dev || (s->phase!='A' && s->phase!='B')) return EPERM;
    char buf[254];size_t n;
    int e=read_small("/sys/module/g0q_ml030/parameters/handoff_final_gate",buf,sizeof(buf),&n);
    if (e || n!=252 || memcmp(buf,"g0q-final-gate-v1 00000000 ",27)) return EPROTO;
    uint8_t digest[32];e=observation(s->disk,bound_dev,digest);
    if (e || memcmp(digest,s->expected,32)) return ESTALE;
    if (s->phase=='A') {
        int claim=open(NODE,O_RDONLY|O_NOFOLLOW|O_EXCL|O_CLOEXEC);
        if (claim<0) return errno;
        struct stat st;int valid=!fstat(claim,&st) && S_ISBLK(st.st_mode) && st.st_rdev==bound_dev;
        if (close(claim) || !valid) return ESTALE;
    }
    uint64_t stamp=now_ms(),nettime=htobe64(stamp);
    if (stamp<60000 || stamp>=495000) return ETIMEDOUT;
    uint8_t frame[92],grant[48];
    memcpy(frame,"M4READY1",8); memcpy(frame+8,s->identity,32);memcpy(frame+40,digest,32);
    uint32_t rows=htonl(s->phase=='A'?9080:9081),zero=0,flags=htonl(s->phase=='A'?31:15);
    memcpy(frame+72,&rows,4);memcpy(frame+76,&zero,4);memcpy(frame+80,&flags,4);memcpy(frame+84,&nettime,8);
    e=send_frame(s->parent,frame,sizeof(frame));
    if (!e) e=bounded_read(s->parent,grant,s->phase=='A'?48:40,stamp+60000);
    if (e) return e;
    if (memcmp(grant,s->phase=='A'?"M4WRITE1":"M4READ01",8)) return EPROTO;
    *until_ms=0;
    if (s->phase=='A') {
        memcpy(&nettime,grant+40,8); *until_ms=be64toh(nettime);
        if (*until_ms!=stamp+60000) return ESTALE;
        return m4_begin_window(s->disk,*until_ms);
    }
    return 0;
}

int m4_ack_release(int peer, const struct m4_handset_session *s, const uint8_t file_hash[32],
                   const struct m4_media_closure *c, uint64_t until)
{
    if (getpid()!=1 || !s || !file_hash || !c || (s->phase!='A' && s->phase!='B')) return EINVAL;
    if (s->phase=='A' && (!until || c->released_ms>=until)) return ETIMEDOUT;
    uint8_t msg[128],ack[40];
    memcpy(msg,"M4CLOSE1",8);memcpy(msg+8,s->identity,32);memcpy(msg+40,c->digest,32);memcpy(msg+72,file_hash,32);
    uint32_t flags=htonl(31),writes=htonl(c->writes);
    uint64_t blocks=htobe64(c->blocks),stamp=htobe64(c->released_ms);
    memcpy(msg+104,&flags,4);memcpy(msg+108,&writes,4);memcpy(msg+112,&blocks,8);memcpy(msg+120,&stamp,8);
    int e=send_frame(peer,msg,sizeof(msg));
    uint64_t now=now_ms();
    if (!e && now>=550000) return ETIMEDOUT;
    if (!e) e=bounded_read(peer,ack,sizeof(ack),now+10000<550000?now+10000:550000);
    if (!e && memcmp(ack,s->phase=='A'?"M4REBOOT":"M4RETURN",8)) e=EPROTO;
    return e;
}

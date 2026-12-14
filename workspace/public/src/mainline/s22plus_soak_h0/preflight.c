/* H0 only. PID 1 for an isolated AArch64 VM with two virtio interfaces.
 * No disk, reset syscall, physical watchdog device, or handset credentials.
 * The guest timer owner emits an observation instead of requesting Download. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <fcntl.h>
#include <net/if.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include "guard.h"

static void park(void)
{
    for (;;) pause();
}

#define CHECK(expr) do { if (!(expr)) { \
    dprintf(2, "P9 ERROR %d %d\n", __LINE__, errno); \
    if (getpid() == 1) park(); \
    _exit(91); }} while (0)

static void delay_until(uint64_t when)
{
    struct timespec at = {.tv_sec = when / NS_S, .tv_nsec = when % NS_S};
    int rc;
    do rc = clock_nanosleep(CLOCK_BOOTTIME, TIMER_ABSTIME, &at, NULL);
    while (rc == EINTR);
    CHECK(!rc);
}

/* Test the real kernel alarm, readback and expiry priority, including
 * expiration in the presence of a queued commit. No mocked syscalls. */
static void timer_checks(void)
{
    uint64_t t;
    for (int i=0; i<8; ++i) {
        struct deadline_pair p = {0};
        int pair[2];
        CHECK(!socketpair(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC, 0, pair));
        t=boot_ns();
        CHECK(start_pair(&p, t+300*NS_MS, t+600*NS_MS));
        if (i==0) {
            CHECK(!switch_pair(&p));
        } else if (i==1) {
            CHECK(!verify_shadow(&p));
        } else {
            CHECK(arm_shadow(&p));
            if (i==2) CHECK(!switch_pair(&p));
            if (i==3) {
                struct itimerspec zero={0};
                CHECK(!timerfd_settime(p.late, 0, &zero, NULL));
                CHECK(!verify_shadow(&p));
            }
            if (i>=4) CHECK(verify_shadow(&p));
            if (i==4) {
                CHECK(write(pair[1], "X", 1)==1);
                delay_until(p.early_ns);
                CHECK(!wait_pair(&p, pair[0], UINT64_MAX));
            }
            if (i==5) {
                close(p.late);
                p.late=fixed_alarm(t+900*NS_MS);
                CHECK(p.late>=0 && !switch_pair(&p));
            }
            if (i==6) {
                CHECK(switch_pair(&p));
                CHECK(!wait_pair(&p, pair[0], UINT64_MAX));
                CHECK(boot_ns()>=p.late_ns);
            }
            if (i==7) {
                CHECK(switch_pair(&p));
                CHECK(!arm_shadow(&p));
            }
        }
        CHECK(p.phase==STOPPED);
        if (i<=5) CHECK(p.early>=0);
        if (p.early>=0) close(p.early);
        if (p.late>=0) close(p.late);
        close(pair[0]); close(pair[1]);
        printf("P9 timer %d\n", i);
    }
}

struct pulse {
    uint64_t stamp, meter;
    uint32_t sequence, op;
};

static int receive_parent(int fd, struct pulse *p)
{
    struct iovec iov = {p, sizeof(*p)};
    union { struct cmsghdr align; char space[CMSG_SPACE(sizeof(struct ucred))]; } u = {0};
    struct msghdr msg = {.msg_iov=&iov, .msg_iovlen=1, .msg_control=u.space,
                          .msg_controllen=sizeof(u.space)};
    if (recvmsg(fd, &msg, MSG_DONTWAIT) != sizeof(*p) ||
        (msg.msg_flags & (MSG_TRUNC|MSG_CTRUNC))) return 0;
    struct cmsghdr *c = CMSG_FIRSTHDR(&msg);
    if (!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_CREDENTIALS ||
        c->cmsg_len!=CMSG_LEN(sizeof(struct ucred)) || CMSG_NXTHDR(&msg,c)) return 0;
    struct ucred peer;
    memcpy(&peer, CMSG_DATA(c), sizeof(peer));
    return peer.pid==1 && peer.uid==0;
}

static int respond(int fd, char k)
{
    return send(fd, &k, 1, MSG_DONTWAIT|MSG_NOSIGNAL)==1;
}

/* No caller-controlled extension time. First timer is always live at start.
 * The guardian has its own process and cannot rely on PID 1 closing the fd. */
static const char *supervise(int fd)
{
    struct deadline_pair p = {0};
    int one=1;
    if (setsockopt(fd, SOL_SOCKET, SO_PASSCRED, &one, sizeof(one)) ||
        !start_pair(&p, 820*NS_S, 32620*NS_S) || !respond(fd,'S')) return "START_FAIL";
    uint32_t next=0;
    uint64_t last=0, meter=0, expires=105*NS_S;
    for (;;) {
        if (!wait_pair(&p,fd,expires)) return "CONTROL_OR_TIMER";
        struct pulse x;
        if (!receive_parent(fd,&x)) return "BAD_SENDER";
        uint64_t now=boot_ns();
        if (now>=expires || x.stamp>now || x.stamp<=last || now-x.stamp>=NS_S ||
            x.meter>x.stamp || x.meter<meter || now-x.meter>=65*NS_S ||
            x.sequence!=next || next>=6600) return "BAD_PULSE";
        if (meter && x.meter!=meter &&
            (x.meter-meter<55*NS_S || x.meter-meter>65*NS_S)) return "BAD_METER";
        if (p.phase==SHORT_ARMED) {
            if (x.op!='A' || !arm_shadow(&p) || !verify_shadow(&p) ||
                !respond(fd,'V')) return "ARM_FAIL";
        } else if (p.phase==VERIFIED) {
            if (x.op!='C' || !switch_pair(&p) || !respond(fd,'L')) return "SWITCH_FAIL";
        } else if (p.phase==SWITCHED) {
            if (x.op=='D') return respond(fd,'D') ? "END_REQUEST" : "LOST_END";
            if (x.op!='P' || !matching_alarm(p.late,p.late_ns) || !respond(fd,'K'))
                return "INVALID_STEP";
        } else return "STATE";
        last=x.stamp;
        meter=x.meter;
        expires=last+8*NS_S;
        if (meter+65*NS_S<expires) expires=meter+65*NS_S;
        ++next;
    }
}

static int guarded_start(void)
{
    int pair[2];
    CHECK(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    pid_t guard=fork();
    CHECK(guard>=0);
    if (!guard) {
        close(pair[0]);
        const char *status=supervise(pair[1]);
        printf("P9 guardian %s %llu\n",status,(unsigned long long)(boot_ns()/NS_MS));
        _exit(0);
    }
    close(pair[1]);
    char k;
    CHECK(read(pair[0],&k,1)==1 && k=='S');
    printf("P9 early\n");
    return pair[0];
}

static void pulse(int fd, char op, uint32_t seq, uint64_t meter, char expect)
{
    struct pulse m={boot_ns(),meter,seq,(uint32_t)op};
    CHECK(send(fd,&m,sizeof m,MSG_NOSIGNAL)==sizeof m);
    if (!expect) return;
    char k;
    struct pollfd ack={fd,POLLIN,0};
    CHECK(poll(&ack,1,1500)>0 && read(fd,&k,1)==1 && k==expect);
}

static void interface(const char *name, const char *ip, const char *mask)
{
    int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
    CHECK(fd>=0);
    struct ifreq req={0};
    CHECK(strlen(name)<sizeof req.ifr_name);
    strcpy(req.ifr_name,name);
    struct sockaddr_in a={.sin_family=AF_INET};
    CHECK(inet_pton(AF_INET,ip,&a.sin_addr)==1);
    memcpy(&req.ifr_addr,&a,sizeof a);
    CHECK(!ioctl(fd,SIOCSIFADDR,&req));
    CHECK(inet_pton(AF_INET,mask,&a.sin_addr)==1);
    memcpy(&req.ifr_addr,&a,sizeof a);
    CHECK(!ioctl(fd,SIOCSIFNETMASK,&req));
    req.ifr_flags=IFF_UP;
    CHECK(!ioctl(fd,SIOCSIFFLAGS,&req));
    close(fd);
}

static int connect_control(void)
{
    struct sockaddr_in peer={.sin_family=AF_INET,.sin_port=htons(47649)};
    CHECK(inet_pton(AF_INET,FIXTURE_CTL_HOST,&peer.sin_addr)==1);
    int s=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    struct timeval timeout={.tv_sec=3};
    CHECK(s>=0 && !setsockopt(s,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout) &&
          !setsockopt(s,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout));
    CHECK(!connect(s,(struct sockaddr*)&peer,sizeof peer));
    return s;
}

static pid_t start_web(char *boot)
{
    int file=open("/proc/sys/kernel/random/boot_id",O_RDONLY|O_CLOEXEC);
    CHECK(file>=0 && read(file,boot,37)==37 && boot[36]=='\n');
    close(file);
    static char data[1<<20];
    memset(data,'Z',sizeof data);
    memcpy(data,boot,37);
    boot[36]=0;
    file=open("/www/sustain.bin",O_WRONLY|O_CREAT|O_EXCL,0444);
    CHECK(file>=0 && write(file,data,sizeof data)==sizeof data && !close(file));
    pid_t pid=fork();
    CHECK(pid>=0);
    if (!pid) {
        CHECK(!setgid(33) && !setuid(33));
        execl("/lighttpd","lighttpd","-D","-f","/server.conf",(char*)NULL);
        _exit(99);
    }
    return pid;
}

struct workers {
    _Atomic uint64_t lease;
    _Atomic uint64_t work[4];
    _Atomic unsigned halted;
};

static void cpu(struct workers *shared, unsigned index, uint64_t end)
{
    cpu_set_t pins;
    CPU_ZERO(&pins); CPU_SET(index,&pins);
    CHECK(!sched_setaffinity(0,sizeof pins,&pins) && nice(10)>=0);
    while (!atomic_load(&shared->halted)) {
        uint64_t now=boot_ns();
        if (now>=end) break;
        if (now>=atomic_load(&shared->lease)) {
            atomic_store(&shared->halted,1);
            _exit(11);
        }
        uint64_t v=UINT64_C(0x3141592653589793);
        __asm__ volatile("" : "+r"(v));
        for (unsigned j=0;j<131072;++j) { v^=v<<13; v^=v>>7; v^=v<<17; }
        CHECK(v==UINT64_C(0xabf6f890466cf44d) && sched_getcpu()==(int)index);
        atomic_fetch_add(&shared->work[index],1);
    }
    _exit(0);
}

static void close_copy(int fd)
{
    if (fd>2) CHECK(!close(fd));
}

static void supervise_work(int ctrl, int g, pid_t web, char mode, uint64_t meter)
{
    struct workers *s=mmap(NULL,sizeof(*s),PROT_READ|PROT_WRITE,
                           MAP_SHARED|MAP_ANONYMOUS,-1,0);
    CHECK(s!=MAP_FAILED && atomic_is_lock_free(&s->lease));
    pid_t workers[4];
    uint64_t start=boot_ns();
    unsigned seconds=mode=='B' ? 1300 : (mode=='N' ? 90 : 12);
    uint64_t end=start+seconds*NS_S;
    s->lease=start+700*NS_MS;
    for (int j=0;j<4;++j) {
        workers[j]=fork();
        CHECK(workers[j]>=0);
        if (!workers[j]) {
            close_copy(ctrl); close_copy(g);
            cpu(s,j,end);
        }
    }
    uint32_t seq=2;
    uint64_t previous=start;
    const char *reason="NORMAL";
    for (unsigned tick=1;tick<=seconds*5;++tick) {
        delay_until(start+tick*200*NS_MS);
        uint64_t now=boot_ns();
        if (tick==6 && mode=='F') {
            delay_until(now+1000*NS_MS);
            now=boot_ns();
        }
        if (now-previous>=700*NS_MS || s->halted) {
            reason="WORKER_EXPIRED";
            break;
        }
        if (waitpid(web,NULL,WNOHANG)!=0) {
            reason="WEB_STOPPED";
            break;
        }
        if (tick==7 && mode=='T') {
            reason="THERMAL_FIXTURE";
            break;
        }
        previous=now;
        if (tick==seconds*5) break;
        s->lease=now+700*NS_MS<end ? now+700*NS_MS : end;
        if (tick%25) continue;
        uint32_t request=htonl(seq), answer=0;
        if (send(ctrl,&request,4,MSG_NOSIGNAL)!=4 ||
            recv(ctrl,&answer,4,MSG_WAITALL)!=4 || answer!=request ||
            boot_ns()-now>=700*NS_MS || s->halted) {
            reason="CONTROL_FAIL";
            break;
        }
        if (tick%300==0) {
            meter=boot_ns(); /* modeled 60-second battery callback */
            printf("P9 meter %u %llu %llu %llu %llu\n",tick/300,
                   (unsigned long long)s->work[0],(unsigned long long)s->work[1],
                   (unsigned long long)s->work[2],(unsigned long long)s->work[3]);
        }
        pulse(g,'P',seq,meter,'K');
        if (seq==154 || seq==255 || seq==256 || seq==257)
            printf("P9 progress %u %llu\n",seq,(unsigned long long)(boot_ns()/NS_MS));
        ++seq;
    }
    uint64_t finished=boot_ns();
    unsigned expired=s->halted;
    s->halted=1;
    uint64_t total=0;
    int failed=0;
    for (unsigned j=0;j<4;++j) {
        int status;
        CHECK(waitpid(workers[j],&status,0)==workers[j]);
        if (!WIFEXITED(status) || WEXITSTATUS(status) || !s->work[j]) ++failed;
        total+=s->work[j];
    }
    if (mode=='F') CHECK(expired && failed>0);
    if (!strcmp(reason,"NORMAL")) {
        CHECK(!expired && !failed && finished>=end && finished-end<500*NS_MS);
        pulse(g,'D',seq,meter,'D');
    }
    printf("P9 work %s %llu %llu %u %d\n", reason,
           (unsigned long long)((finished-start)/NS_MS),
           (unsigned long long)total,seq,failed);
    close(g);
    park();
}

int main(void)
{
    if (getpid()!=1) return 77;
    int console=open("/fixture-console",O_RDWR|O_NOCTTY);
    if (console<0) park();
    for (int i=0;i<3;i++) CHECK(dup2(console,i)==i);
    close_copy(console);
    setvbuf(stdout,NULL,_IONBF,0);
    signal(SIGPIPE,SIG_IGN);
    CHECK(!mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC|MS_NODEV,NULL));
    int fd=open("/fixture-mode",O_RDONLY);
    char mode;
    CHECK(fd>=0 && read(fd,&mode,1)==1 && strchr("BNCVLSFTAUR",mode));
    close(fd);
    timer_checks();
    int g=guarded_start();
    interface("lo",FIXTURE_LOOP,FIXTURE_LOOP_MASK);
    for (int i=0;i<2;i++) {
        int fd=socket(AF_INET,SOCK_DGRAM,0);
        struct ifreq req={0};
        strcpy(req.ifr_name,i?"eth1":"eth0");
        CHECK(fd>=0 && !ioctl(fd,SIOCGIFHWADDR,&req));
        close(fd);
        int role=req.ifr_hwaddr.sa_data[5];
        CHECK(role==1 || role==2);
        if (role==1) interface(req.ifr_name,FIXTURE_LAN_DEVICE,FIXTURE_LAN_MASK);
        else interface(req.ifr_name,FIXTURE_CTL_DEVICE,FIXTURE_CTL_MASK);
    }
    char boot[37]={0};
    pid_t web=start_web(boot);
    if (mode=='B') delay_until(60*NS_S);
    int ctrl=connect_control();
    CHECK(send(ctrl,boot,36,MSG_NOSIGNAL)==36);
    char permission;
    CHECK(recv(ctrl,&permission,1,0)==1);
    if (permission=='X') {
        printf("P9 refused\n");
        close(g);
        park();
    }
    CHECK(permission=='Y');
    uint64_t meter=boot_ns();
    if (mode=='U') {
        pid_t foreign=fork();
        CHECK(foreign>=0);
        if (!foreign) {
            pulse(g,'A',0,meter,0);
            _exit(0);
        }
        park();
    }
    if (mode=='C') { close(g); park(); }
    pulse(g,'A',0,meter,'V');
    printf("P9 verified\n");
    if (mode=='V') park();
    pulse(g,'C',1,meter,'L');
    printf("P9 switched\n");
    if (mode=='L') park();
    if (mode=='A') { pulse(g,'A',2,meter,0); park(); }
    if (mode=='R') { pulse(g,'P',1,meter,0); park(); }
    supervise_work(ctrl,g,web,mode,meter);
    return 0;
}

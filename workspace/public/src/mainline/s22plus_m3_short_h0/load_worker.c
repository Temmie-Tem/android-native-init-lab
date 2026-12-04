#define _GNU_SOURCE
#include <errno.h>
#include <poll.h>
#include <linux/audit.h>
#include <linux/capability.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <sys/syscall.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MS 1000000ULL
struct credit { uint64_t start, sample; };
static uint64_t ns(clockid_t clk) {
    struct timespec t;
    if (clock_gettime(clk,&t)) _exit(111);
    return (uint64_t)t.tv_sec*1000000000ULL+t.tv_nsec;
}
/* fd 3 carries credits and results. fd 4 reports observer revocation. */
static int confine(void) {
    struct __user_cap_header_struct hdr = {_LINUX_CAPABILITY_VERSION_3, 0};
    struct __user_cap_data_struct caps[2] = {0};
    if (syscall(SYS_capget,&hdr,caps) || caps[0].effective || caps[1].effective ||
        caps[0].permitted || caps[1].permitted || caps[0].inheritable || caps[1].inheritable) return -1;
#define ALLOW(sysno) BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,sysno,0,1), BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW)
    struct sock_filter code[] = {
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_AARCH64,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
        ALLOW(SYS_ppoll), ALLOW(SYS_clock_gettime), ALLOW(SYS_clock_nanosleep), ALLOW(SYS_exit), ALLOW(SYS_exit_group),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_recvfrom,2,0),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_write,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,3,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS)
    };
#undef ALLOW
    struct sock_fprog prog = {sizeof(code)/sizeof(code[0]), code};
    return prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&prog);
}
int main(void) {
    struct rlimit cpu={3,3}, core={0,0};
    if (getuid()!=1000 || geteuid()!=1000 || getgid()!=1000 || getegid()!=1000 ||
        prctl(PR_GET_NO_NEW_PRIVS,0,0,0,0)!=1 || setrlimit(RLIMIT_CPU,&cpu) || setrlimit(RLIMIT_CORE,&core) || confine()) return 1;
    struct credit c;
    if (recv(3,&c,sizeof(c),MSG_DONTWAIT)!=sizeof(c)) return 2;
    uint64_t start=c.start, initial=ns(CLOCK_PROCESS_CPUTIME_ID);
    if (c.sample<start || c.sample>ns(CLOCK_BOOTTIME) || start>180000*MS+12000*MS) return 2;
    volatile uint32_t accumulator=1;
    uint64_t tick=ns(CLOCK_BOOTTIME);
    for (;;) {
        uint64_t now=ns(CLOCK_BOOTTIME);
        if (now>=start+12000*MS) break;
        struct credit next;
        ssize_t n=recv(3,&next,sizeof(next),MSG_DONTWAIT);
        if (n>=0) {
            if (n!=sizeof(next) || next.start!=start || next.sample<c.sample || next.sample>now) return 3;
            c=next;
        } else if (errno!=EAGAIN && errno!=EWOULDBLOCK) return 3;
        struct pollfd watch={4,POLLIN,0};
        if (poll(&watch,1,0)!=0 || now>=c.sample+1500*MS) return 4;
        tick=now;
        uint64_t stop=tick+20*MS;
        if (c.sample+1500*MS<stop) stop=c.sample+1500*MS;
        if (start+12000*MS<stop) stop=start+12000*MS;
        while (ns(CLOCK_BOOTTIME)<stop && ns(CLOCK_PROCESS_CPUTIME_ID)<2900*MS)
            accumulator = accumulator*1664525U+1013904223U;
        uint64_t wake=tick+100*MS;
        if (start+12000*MS<wake) wake=start+12000*MS;
        struct timespec when={wake/1000000000ULL,wake%1000000000ULL};
        int err;
        do { err=clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&when,NULL); } while (err==EINTR);
        if (err) return 5;
    }
    uint64_t used=ns(CLOCK_PROCESS_CPUTIME_ID)-initial;
    return used>0 && used<3000*MS && write(3,&used,sizeof(used))==sizeof(used) ? 0 : 6;
}

// SPDX-License-Identifier: GPL-2.0-only
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/audit.h>
#include <linux/capability.h>
#include <linux/filter.h>
#include <linux/openat2.h>
#include <linux/seccomp.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <termios.h>
#include <unistd.h>

#define REQUIRE(x) do { if (!(x)) { int e=errno; dprintf(2,"CT1 check=line%d value=errno_%d limit=success\n",__LINE__,e); _exit(111); } } while (0)
#define DENY(call) BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,__NR_##call,0,1), \
    BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM)
static void restrict_root(void)
{
    struct sock_filter rules[]={
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_AARCH64,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
        // libc and systemd must fall back to clone with inspectable flags.
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone3,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|ENOSYS),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone,1,0),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_unshare,0,4),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
        BPF_JUMP(BPF_JMP|BPF_JSET|BPF_K,CLONE_NEWUSER,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
        DENY(io_uring_setup),DENY(io_uring_enter),DENY(io_uring_register),
        DENY(fsconfig),DENY(open_by_handle_at),
        DENY(mount),DENY(umount2),DENY(pivot_root),DENY(open_tree),DENY(move_mount),
        DENY(fsopen),DENY(fspick),DENY(fsmount),DENY(mount_setattr),
        DENY(setns),DENY(kexec_load),DENY(kexec_file_load),DENY(bpf),DENY(perf_event_open),
        DENY(init_module),DENY(finit_module),DENY(delete_module),DENY(mknodat),
        DENY(syslog),DENY(swapon),DENY(swapoff),DENY(acct),DENY(reboot),
        DENY(clock_settime),DENY(clock_adjtime),DENY(adjtimex),DENY(settimeofday),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW)
    };
    struct sock_fprog filter={sizeof rules/sizeof *rules,rules};
    // Installed with CAP_SYS_ADMIN in the private user namespace. Preserve
    // normal setuid semantics for Debian sudo inside that mapping only.
    REQUIRE(prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&filter)==0);
    // sshd-session needs SYS_CHROOT for pre-auth privilege separation.
    unsigned long long allow=(1ULL<<CAP_CHOWN)|(1ULL<<CAP_DAC_OVERRIDE)|(1ULL<<CAP_FOWNER)|
        (1ULL<<CAP_FSETID)|(1ULL<<CAP_KILL)|(1ULL<<CAP_SETGID)|(1ULL<<CAP_SETUID)|
        (1ULL<<CAP_SETPCAP)|(1ULL<<CAP_SYS_CHROOT)|(1ULL<<CAP_NET_BIND_SERVICE)|
        (1ULL<<CAP_AUDIT_WRITE);
    for(int i=0;i<=CAP_LAST_CAP;i++)
        if(!(allow&(1ULL<<i))) REQUIRE(prctl(PR_CAPBSET_DROP,i,0,0,0)==0);
}

static void command(const char *file,const char *a,const char *b)
{
    pid_t child=fork();
    REQUIRE(child>=0);
    if(!child) {
        execl(file,file,a,b,NULL);
        _exit(127);
    }
    int st;
    REQUIRE(waitpid(child,&st,0)==child);
    if(st) dprintf(2,"CT1 check=helper status=%d limit=0\n",st);
    REQUIRE(!st);
}

static void put(const char *file,const char *s)
{
    int fd=open(file,O_WRONLY|O_CLOEXEC);
    REQUIRE(fd>=0);
    REQUIRE(write(fd,s,strlen(s))==(ssize_t)strlen(s));
    REQUIRE(close(fd)==0);
}

static int syncpipe[2];
static int child_main(void *arg)
{
    char go;
    close(syncpipe[1]);
    REQUIRE(prctl(PR_SET_PDEATHSIG,SIGKILL)==0);
    REQUIRE(read(syncpipe[0],&go,1)==1 && go=='Y');
    REQUIRE(setresgid(0,0,0)==0 && setresuid(0,0,0)==0);
    REQUIRE(getpid()==1);
    REQUIRE(unshare(CLONE_NEWCGROUP)==0);
    REQUIRE(mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL)==0);
    REQUIRE(sethostname("ct1",3)==0);
    command("/usr/bin/net","inside",NULL);
    // Clone the volume and its read-only submounts into this namespace.
    // Never hand a reference to the old tree to the service manager.
    REQUIRE(mount("/ct","/ct",NULL,MS_BIND|MS_REC,NULL)==0);
    // Linux checks proc visibility against the inherited mount before
    // allowing a PID-namespace procfs. Create it before detaching that tree.
    unsigned long safe=MS_NOSUID|MS_NOEXEC|MS_NODEV;
    REQUIRE(mount("proc","/ct/proc","proc",safe|MS_RDONLY,NULL)==0);
    REQUIRE(chdir("/ct")==0);
    REQUIRE(syscall(SYS_pivot_root,".",".")==0);
    REQUIRE(umount2(".",MNT_DETACH)==0);
    REQUIRE(chdir("/")==0);
    const char *masks[]={"/proc/kcore","/proc/kallsyms","/proc/kmsg","/proc/keys","/proc/timer_list"};
    for(size_t i=0;i<sizeof masks/sizeof *masks;i++) {
        struct stat st;
        if(stat(masks[i],&st)<0) { REQUIRE(errno==ENOENT); continue; }
        REQUIRE(mount("/dev/null",masks[i],NULL,MS_BIND,NULL)==0);
        REQUIRE(mount(NULL,masks[i],NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NOSUID|MS_NOEXEC,NULL)==0);
    }
    REQUIRE(mount("tmpfs","/sys","tmpfs",safe,"size=1m,mode=755")==0);
    REQUIRE(mkdir("/sys/fs",0755)==0 && mkdir("/sys/fs/cgroup",0755)==0);
    REQUIRE(mount("none","/sys/fs/cgroup","cgroup2",safe,NULL)==0);
    REQUIRE(mount(NULL,"/sys",NULL,MS_REMOUNT|MS_RDONLY|safe,NULL)==0);
    REQUIRE(mount("devpts","/dev/pts","devpts",MS_NOSUID|MS_NOEXEC,
                  "newinstance,ptmxmode=0666,mode=0620,gid=5,max=64")==0);
    REQUIRE(mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV,"mode=755,size=32m")==0);
    REQUIRE(mount("tmpfs","/dev/shm","tmpfs",safe,"mode=1777,size=16m")==0);
    REQUIRE(mkdir("/run/log",0755)==0);
    REQUIRE(mount("tmpfs","/run/log","tmpfs",safe,"size=8m,nr_inodes=128,mode=755")==0);
    const struct rlimit files={1024,4096};
    REQUIRE(setrlimit(RLIMIT_NOFILE,&files)==0);
    REQUIRE(mkdir("/run/sshd",0755)==0);
    int fd=open("/dev/null",O_RDWR);
    REQUIRE(fd>=0);
    for(int i=0;i<3;i++) REQUIRE(dup2(fd,i)==i);
    REQUIRE(close_range(3,~0U,0)==0);
    restrict_root();
    REQUIRE(clearenv()==0);
    setenv("container","ct1",1);
    setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1);
    umask(022);
    execl("/usr/lib/systemd/systemd","/sbin/init","--system",arg,
          "--crash-action=freeze","--log-target=console",NULL);
    _exit(112);
}

static void mapped(pid_t pid,const char *name)
{
    char file[96];
    snprintf(file,sizeof file,"/proc/%d/%s_map",pid,name);
    put(file,"0 200000 65536");
}

static int report(bool errors)
{
    int root=open("/ct",O_DIRECTORY|O_PATH|O_NOFOLLOW);
    REQUIRE(root>=0);
    struct open_how how={.flags=O_RDONLY|O_NONBLOCK|O_CLOEXEC,
        .resolve=RESOLVE_BENEATH|RESOLVE_NO_SYMLINKS|RESOLVE_NO_XDEV};
    int fd=syscall(SYS_openat2,root,errors ? "failures" : "report",&how,sizeof how);
    if(fd<0) return 1;
    struct stat st;
    REQUIRE(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size<(errors ? 65536 : 4096));
    char buf[65536];
    int n=read(fd,buf,sizeof buf-1);
    REQUIRE(n>=0);
    for(int i=0;i<n;i++) {
        if(errors) REQUIRE((buf[i]>=32 && buf[i]<=126) || buf[i]==10);
        else REQUIRE(strchr("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.= -\n",buf[i]) && buf[i]);
    }
    REQUIRE(write(1,buf,n)==n);
    return 0;
}

int main(int argc,char **argv)
{
    REQUIRE(argc==2);
    if(!strcmp(argv[1],"acm")) {
        int log=open("/run/ct1.result",O_RDONLY);
        char buf[8192];
        ssize_t n=read(log,buf,sizeof buf);
        int fd=open("/dev/ttyGS0",O_WRONLY|O_NONBLOCK|O_NOCTTY);
        if(n>0 && fd>=0) (void)!write(fd,buf,n);
        return 0;
    }
    if(!strcmp(argv[1],"read")) return report(false);
    if(!strcmp(argv[1],"errors")) return report(true);
    bool first=!strcmp(argv[1],"first");
    bool second=!strcmp(argv[1],"second");
    REQUIRE(first || second || !strcmp(argv[1],"third"));
    REQUIRE(setgroups(0,NULL)==0);
    REQUIRE(pipe2(syncpipe,O_CLOEXEC)==0);
    static char stack[262144] __attribute__((aligned(16)));
    pid_t child=clone(child_main,stack+sizeof stack,CLONE_NEWUSER|CLONE_NEWPID|
        CLONE_NEWUTS|CLONE_NEWIPC|CLONE_NEWNS|CLONE_NEWNET|SIGCHLD,
        first ? "--unit=first.target" : second ? "--unit=second.target" : "--unit=third.target");
    REQUIRE(child>0);
    close(syncpipe[0]);
    mapped(child,"uid");
    mapped(child,"gid");
    char num[32];
    snprintf(num,sizeof num,"%d",child);
    put(first ? "box/cgroup.procs" : second ? "second/cgroup.procs" : "third/cgroup.procs",num);
    command("/usr/bin/net","outer",num);
    REQUIRE(write(syncpipe[1],"Y",1)==1);
    close(syncpipe[1]);
    int st;
    if(first || second) {
        while(access(first ? "/run/ct1.stop" : "/run/ct2.stop",F_OK)) {
            if(waitpid(child,&st,WNOHANG)!=0) return 1;
            usleep(100000);
        }
        // We are the sole reaper. The child's PID cannot be reused here.
        REQUIRE(kill(child,SIGKILL)==0);
    }
    REQUIRE(waitpid(child,&st,0)==child);
    printf("CT1 init wait=%d\n",st);
    return WIFSIGNALED(st) && WTERMSIG(st)==SIGKILL ? 0 : 1;
}

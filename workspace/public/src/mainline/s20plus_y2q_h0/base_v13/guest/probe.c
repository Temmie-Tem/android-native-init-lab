// SPDX-License-Identifier: GPL-2.0-only
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sched.h>
#include <sys/stat.h>
#include <sys/resource.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int failures;
static void check(const char *name,long value,long expected)
{
    printf("check=%s value=%ld limit=%ld ok=%u\n",name,value,expected,value==expected);
    failures+=value!=expected;
}
static long number(const char *f)
{
    FILE *in=fopen(f,"r");
    long v=-1;
    if(in) { if(fscanf(in,"%ld",&v)!=1) v=-1; fclose(in); }
    return v;
}
static void denied(const char *name,const char *path)
{
    int fd=open(path,O_WRONLY|O_CLOEXEC);
    // Never issue a valid device command even if isolation is broken.
    if(fd>=0) {
        (void)!write(fd,"",0);
        close(fd);
    }
    printf("check=%s value=%d limit=unwritable ok=%u\n",name,fd<0 ? errno:0,fd<0);
    failures+=fd>=0;
}
static long stat_cpu(void)
{
    FILE *in=fopen("/sys/fs/cgroup/cpu.stat","r");
    long v=-1;
    char key[96];
    if(in) {
        while(fscanf(in,"%95s%ld",key,&v)==2)
            if(!strcmp(key,"nr_throttled")) break;
        fclose(in);
    }
    return v;
}
int main(void)
{
    setbuf(stdout,NULL);
    check("uid",getuid(),0);
    check("memory",number("/sys/fs/cgroup/memory.max"),512L<<20);
    check("pids",number("/sys/fs/cgroup/pids.max"),96);
    check("cpu",number("/sys/fs/cgroup/cpu.max"),75000);
    struct rlimit files;
    check("nofile",getrlimit(RLIMIT_NOFILE,&files)==0 && files.rlim_max<=4096,1);
    check("detached",access("/keeper",F_OK),-1);
    FILE *mounts=fopen("/proc/self/mounts","r");
    if(!mounts) return 1;
    char info[2048];
    int pts=0,config=0;
    while(fgets(info,sizeof info,mounts)) {
        if(strstr(info," /dev/pts devpts ") && strstr(info,",max=64")) pts=1;
        if(strstr(info," /etc/ssh/sshd_config ") && strstr(info," ro,")) config=1;
    }
    fclose(mounts);
    check("devpts",pts,1);
    check("config_ro",config,1);
    int masked=1;
    const char *masks[]={"/proc/kcore","/proc/kallsyms","/proc/kmsg","/proc/keys","/proc/timer_list"};
    struct stat st,zero;
    if(stat("/dev/null",&zero)) return 1;
    for(size_t i=0;i<sizeof masks/sizeof *masks;i++)
        if(stat(masks[i],&st)?errno!=ENOENT:st.st_dev!=zero.st_dev || st.st_ino!=zero.st_ino) masked=0;
    check("proc_masks",masked,1);
    denied("ssh_config","/etc/ssh/sshd_config");
    // Invalid operands. Always check the filter result, even on kernels
    // compiled without io_uring.
#define FILTER(name,arg,e) do { long ret=syscall(SYS_##name,(long)(arg),0L,0L,0L,0L,0L); \
    check(#name,ret<0 ? errno:0,e); } while (0)
    FILTER(io_uring_setup,0,EPERM);
    FILTER(io_uring_register,-1,EPERM);
    FILTER(io_uring_enter,-1,EPERM);
    FILTER(open_tree,-1,EPERM);
    FILTER(move_mount,-1,EPERM);
    FILTER(mount_setattr,-1,EPERM);
    FILTER(clone3,0,ENOSYS);
    FILTER(unshare,CLONE_NEWUSER,EPERM);
    FILTER(clone,CLONE_NEWUSER|CLONE_THREAD,EPERM);
    denied("panel","/sys/kernel/y2q_panel");
    denied("heartbeat","/sys/kernel/y2q_pulse");
    denied("return","/sys/kernel/y2q_slot");
    denied("charger","/sys/kernel/y2q_power");
    denied("station","/sys/kernel/y2q_station");
    denied("usb","/config/usb_gadget/y2q/UDC");
    denied("mux","/dev/i2c-0");
    denied("watchdog","/dev/watchdog");
    denied("sysrq","/proc/sysrq-trigger");
    denied("sysctl","/proc/sys/kernel/sysrq");
    denied("sysfs","/sys/kernel/uevent_helper");
    denied("parent_limit","/sys/fs/cgroup/memory.max");
    int fd=open("/dev/null",O_RDONLY);
    int rc=syscall(SYS_finit_module,fd,"",0);
    check("module",rc<0 ? errno:0,EPERM);
    close(fd);
    rc=mount(NULL,"/proc",NULL,MS_REMOUNT,NULL);
    check("remount",rc<0 ? errno:0,EPERM);
    // SIGKILL from a member of the namespace cannot terminate its init.
    kill(1,SIGKILL);
    usleep(100000);
    check("pid1_protected",kill(1,0),0);
    if(failures) return 1;
    pid_t pids[128];
    int n=0,status;
    while(n<128) {
        pid_t pid=fork();
        if(pid<0) break;
        if(!pid) { sleep(5); _exit(0); }
        pids[n++]=pid;
    }
    int e=errno;
    printf("forks=%d max=96\n",n);
    check("fork_limit",n && n<96 ? e:0,EAGAIN);
    while(n) { kill(pids[--n],SIGKILL); waitpid(pids[n],NULL,0); }
    long before=stat_cpu();
    pid_t pid=fork();
    if(!pid) {
        alarm(2);
        for(;;) __asm__ volatile("" ::: "memory");
    }
    if(pid>0) waitpid(pid,NULL,0);
    check("cpu_throttled",stat_cpu()>before,1);
    pid=fork();
    if(!pid) {
        alarm(40);
        size_t size=600ul<<20;
        volatile char *a=mmap(NULL,size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
        if(a==MAP_FAILED) _exit(2);
        for(size_t i=0;i<size;i+=4096) a[i]=1;
        _exit(3);
    }
    status=0;
    if(pid>0) waitpid(pid,&status,0);
    check("memory_signal",WIFSIGNALED(status)?WTERMSIG(status):0,SIGKILL);
    printf("peak_bytes=%ld limit_bytes=%ld\n",number("/sys/fs/cgroup/memory.peak"),512L<<20);
    return failures!=0;
}

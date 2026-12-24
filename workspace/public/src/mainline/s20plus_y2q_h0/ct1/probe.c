// SPDX-License-Identifier: GPL-2.0-only
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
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

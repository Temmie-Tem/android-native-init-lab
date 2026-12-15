/* Diskless ARM64 VM only. The exact board guardian fragment is included
 * after substituting the reboot sink. Synthetic time is used at boundaries. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/reboot.h>
#include <limits.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/timerfd.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int logfd, ready=1, tick;
static uint64_t model[3];
static uint64_t now_ms(void)
{
    struct timespec t;
    if (tick && tick<=3) return model[tick++-1];
    if (clock_gettime(CLOCK_BOOTTIME,&t)) return UINT64_MAX;
    return 180000 + (uint64_t)t.tv_sec*1000 + t.tv_nsec/1000000;
}
static int recovery_platform_ready(void) {return ready;}
static void intercept(int nr,unsigned a,unsigned b,unsigned cmd,const char *arg)
{
    _exit(nr==SYS_reboot && a==LINUX_REBOOT_MAGIC1 && b==LINUX_REBOOT_MAGIC2 &&
          cmd==LINUX_REBOOT_CMD_RESTART2 && arg && !strcmp(arg,"download")?93:95);
}
#define syscall intercept
#include "owner.inc"
#undef syscall

static void fail(int line)
{
    dprintf(logfd,"failure %d %d\nN9 end\n",line,errno);
    for (;;) pause();
}
#define CK(test) do { if (!(test)) fail(__LINE__); } while (0)
static void write_meter(const char *value)
{
    int fd=open("/sys/module/pc_service_power/completed_ms",O_WRONLY|O_CREAT|O_TRUNC,0400);
    CK(fd>=0 && write(fd,value,strlen(value))==(ssize_t)strlen(value) && !close(fd));
}
static int synthetic(unsigned age,unsigned elapsed)
{
    int p[2]; char buf[32];
    CK(!socketpair(AF_UNIX,SOCK_SEQPACKET,0,p));
    int n=snprintf(buf,sizeof buf,"%u\n",200000U+elapsed-age);
    CK(n>0 && send(p[1],buf,n,0)==n);
    model[0]=200000;model[1]=200000;model[2]=200000+elapsed;tick=1;
    int ok=sample_current(&p[0],-1);
    CK(tick==4); tick=0; close(p[0]);close(p[1]);return ok;
}
static void reset_stage(void)
{
    CK(!munmap(loss_stage,sizeof(*loss_stage)));loss_stage=NULL;return_armed=0;
    CK(!unlink(RETURN_SOCKET));
}
static void finish(int code)
{
    int st;
    pid_t child=waitpid(-1,&st,0);
    CK(child>1 && WIFEXITED(st) && WEXITSTATUS(st)==code);
    /* Reap the reader adopted by PID 1 before another case. */
    while ((child=waitpid(-1,&st,0))>0) {}
    CK(errno==ECHILD);
    reset_stage();
}
int main(void)
{
    if(getpid()!=1) return 2;
    logfd=open("/fixture-console",O_WRONLY|O_NOFOLLOW);
    CK(logfd>=0 && !mkdir("/control",0700) && !mkdir("/sys",0755)
       && !mkdir("/sys/module",0755) && !mkdir("/sys/module/pc_service_power",0755));
    CK(synthetic(89999,999) && !synthetic(90000,999) && !synthetic(89999,1000));
    CK(!fresh_completion("200001\n",7,200000) && !fresh_completion("01\n",3,200000));
    dprintf(logfd,"boundaries passed\n");
    write_meter("180000\n");
    CK(m4_start_return_owner()==0 && m4_start_return_owner()!=0);
    usleep(1200000);
    CK(atomic_load(loss_stage)==LOSS_IDLE);
    CK(!m4_request_end("/control",'D'));finish(93);
    dprintf(logfd,"control returned\n");
    write_meter("90000\n");
    CK(m4_start_return_owner()==0);finish(93);
    dprintf(logfd,"stale returned\n");
    write_meter("broken\n");
    CK(m4_start_return_owner()==0);finish(93);
    dprintf(logfd,"malformed returned\n");
    write_meter("180000\n");
    CK(m4_start_return_owner()==0);
    usleep(1200000);
    CK(loss_after_seal()==1);
    uint64_t start=now_ms();
    CK(loss_after_seal()==0 && !loss_commit() && atomic_load(loss_stage)==LOSS_DROPPED);
    /* Deliberately omit PID 1's normal D in this VM case only. */
    finish(93);
    uint64_t delay=now_ms()-start;
    CK(delay>=900 && delay<1700);
    dprintf(logfd,"without D wait_ms=%llu\n",(unsigned long long)delay);
    ready=0;write_meter("broken\n");
    CK(m4_start_return_owner()==0);finish(73);
    dprintf(logfd,"unready refused\nN9 end\n");
    for (;;) pause();
}

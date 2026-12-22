/* ARM64 virt only. Adapted from s22plus_honeydispatch_h0/init.c.
 * No hardware watchdog, Download syscall or handset block path. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sched.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include "../../../mainline/s22plus_soak_h0/guard.h"

#define MS() (boot_ns()/NS_MS)
#define BOOT (45*NS_S)
#define STOP (390*NS_S) /* VM observation ceiling only */
#define GAP (15*NS_S)
#define PERIOD (5*NS_S)
#define STABLE (300*NS_S)

static int channel;
static _Noreturn void poweroff(const char *reason)
{
    dprintf(2,"VM DOWNLOAD %s ms=%lu\n",reason,MS());
    reboot(RB_POWER_OFF);
    for (;;) pause();
}

static _Noreturn void failed(const char *reason)
{
    dprintf(2,"VM FAIL %s ms=%lu\n",reason,MS());
    shutdown(channel,SHUT_RDWR); /* also stops a monitor racing an exec failure */
    for (;;) pause();
}

/* No ext4 references or blocking probes here. Only the pre-exec coordinator
 * retains the other end. A missed deadline wins over a queued result. */
static _Noreturn void guardian(void)
{
    struct deadline_pair timers = {0};
    if (unshare(CLONE_NEWNS) || mount(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL) ||
        !start_pair(&timers,BOOT,STOP) || write(channel,"R",1)!=1)
        poweroff("guardian");
    uint64_t until=BOOT, sample, previous=0;
    for (;;) {
        if (!wait_pair(&timers,channel,until))
            poweroff(boot_ns()>=until ? "deadline" : "failure");
        if (recv(channel,&sample,sizeof sample,MSG_TRUNC)!=sizeof sample)
            poweroff("channel");
        if (!sample) poweroff("test-end");
        if (boot_ns()>=timers.late_ns) poweroff("ceiling");
        if (!previous && (!arm_shadow(&timers) || !verify_shadow(&timers) ||
                          !switch_pair(&timers))) poweroff("alarm");
        uint64_t now=boot_ns();
        if (now>=until || sample<=previous || now<sample || now-sample>=2*PERIOD)
            poweroff("stale");
        previous=sample;
        until=sample+GAP;
        dprintf(2,"VM FEED ms=%lu age=%lu\n",now/NS_MS,(now-sample)/NS_MS);
        if (write(channel,"K",1)!=1) poweroff("lost");
    }
}

static void start_guardian(void)
{
    int pair[2];
    if (socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair)) poweroff("socket");
    pid_t pid=fork();
    if (pid<0) poweroff("fork");
    if (!pid) {
        close(pair[1]);
        channel=pair[0];
        guardian();
    }
    close(pair[0]);
    channel=pair[1];
    char ready;
    if (read(channel,&ready,1)!=1 || ready!='R') poweroff("startup");
}

/* One fixed VM release. Two preallocated pages, adjacent generations.
 * Refuse either torn page, a missing file, or an impossible transition. */
struct record { uint32_t magic, seq, count, check; };
struct page { struct record r[256]; };
static struct page slots[2];
static struct record state;
static int counter;

static struct page encode(uint32_t seq, uint32_t count)
{
    struct page p;
    for (int i=0;i<256;i++)
        p.r[i]=(struct record){0x564d3031,seq,count,~(seq ^ (count<<16))};
    return p;
}

static void publish(unsigned count)
{
    uint32_t seq=state.seq+1;
    struct page next=encode(seq,count), check;
    off_t off=(seq%2)*sizeof next;
    /* A long-lived writable handle would prevent a read-only remount. */
    int writer=open(count ? "/root/attempts" : "/attempts",
                    O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    struct stat a,b;
    if (!seq || writer<0 || fstat(counter,&a) || fstat(writer,&b) ||
        a.st_dev!=b.st_dev || a.st_ino!=b.st_ino || b.st_nlink!=1 || b.st_size!=sizeof slots ||
        pwrite(writer,&next,sizeof next,off)!=sizeof next || fsync(writer) || close(writer) ||
        pread(counter,&check,sizeof check,off)!=sizeof check || memcmp(&check,&next,sizeof next))
        failed("counter-write");
    state=next.r[0];
    dprintf(2,"VM COUNT %u seq=%u ms=%lu\n",count,seq,MS());
}

static void spend(void)
{
    struct stat s;
    counter=open("/root/attempts",O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if (counter<0 || fstat(counter,&s) || !S_ISREG(s.st_mode) || s.st_nlink!=1 ||
        s.st_size!=sizeof slots || pread(counter,slots,sizeof slots,0)!=sizeof slots)
        failed("counter-open");
    for (unsigned i=0;i<2;i++) {
        struct record r=slots[i].r[0];
        struct page want=encode(r.seq,r.count);
        if (r.seq%2!=i || r.count>2 || memcmp(&want,&slots[i],sizeof want))
            failed("counter-invalid");
    }
    int newest=slots[1].r[0].seq>slots[0].r[0].seq;
    state=slots[newest].r[0];
    struct record old=slots[!newest].r[0];
    if (state.seq-old.seq!=1 || (state.count && state.count!=old.count+1) ||
        (!state.count && !old.count && state.seq!=1)) failed("counter-order");
    if (state.count>=2) failed("exhausted");
    publish(state.count+1);
}

static int usable(const char *path)
{
    struct statvfs fs;
    struct stat disk, root;
    return !stat("/dev/vda",&disk) && !stat(path,&root) && root.st_dev==disk.st_rdev &&
           !statvfs(path,&fs) && !(fs.f_flag&ST_RDONLY) && fs.f_favail &&
           fs.f_bavail*fs.f_frsize >= (8<<20);
}

static int script(const char *action)
{
    pid_t child=fork();
    if (!child) {
        execl("/bin/sh","sh","-e","/resident/check.sh",action,(char *)NULL);
        _exit(127);
    }
    int status;
    if (child<0 || waitpid(child,&status,0)!=child || !WIFEXITED(status)) failed("probe");
    return WEXITSTATUS(status);
}

static void supervise(void)
{
    uint64_t first=0;
    for (;;) {
        uint64_t sample=boot_ns();
        if (!usable("/")) failed("root");
        int rc=script(first ? "check" : "start");
        if (!first && rc==10) { usleep(250000); continue; }
        if (rc || !usable("/") || syncfs(counter)) failed("health");
        char ack;
        if (write(channel,&sample,sizeof sample)!=sizeof sample ||
            read(channel,&ack,1)!=1 || ack!='K') failed("guardian");
        int finish=0;
        if (!first) {
            first=boot_ns();
            int action=script("inject");
            finish=action==11;
            if (action && !finish) failed("injection");
        } else if (sample-first>=STABLE && state.count) {
            publish(0);
        } else if (!state.count) {
            finish=1;
        }
        if (finish) {
            /* End only the fixture. Real residency would keep sampling. */
            uint64_t end=0;
            if (write(channel,&end,sizeof end)!=sizeof end) failed("end");
            for (;;) pause();
        }
        uint64_t due=sample+PERIOD;
        struct timespec t={due/NS_S,due%NS_S};
        if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&t,NULL)) failed("clock");
    }
}

int main(void)
{
    if (getpid()!=1) return 1;
    start_guardian();
    if (mount("devtmpfs","/dev","devtmpfs",0,NULL)) failed("dev");
    FILE *list=fopen("/modules","r");
    if (!list) failed("modules");
    char path[128];
    while (fscanf(list,"%127s",path)==1) {
        int fd=open(path,O_RDONLY);
        if (fd<0 || syscall(SYS_finit_module,fd,"",0)) failed(path);
        close(fd);
    }
    fclose(list);
    for (int i=0;i<40 && access("/dev/vda",F_OK);i++) usleep(50000);
    if (mount("/dev/vda","/root","ext4",MS_NOATIME,"nodiscard")) failed("mount");
    if (!usable("/root")) failed("space");
    spend();
    int init=open("/root/usr/lib/systemd/systemd",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if (init<0 || mount("/dev","/root/dev",NULL,MS_MOVE,NULL) || chdir("/root") ||
        mount(".","/",NULL,MS_MOVE,NULL) || chroot(".") || chdir("/")) failed("handoff");
    setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1);
    pid_t monitor=fork();
    if (monitor<0) failed("monitor");
    if (!monitor) {
        close(init);
        supervise();
    }
    dprintf(2,"VM HANDOFF ms=%lu\n",MS());
    char *argv[]={"/sbin/init","--unit=resident.target",NULL};
    execveat(init,"",argv,environ,AT_EMPTY_PATH);
    failed("exec");
}

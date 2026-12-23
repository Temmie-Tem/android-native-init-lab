/* Disposable ARM64 VM only. Run the disk job under RAM PID 1.
 * Neither dpkg nor a failing disk owns the only path back. */
#define _GNU_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <sched.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

static int done(pid_t child)
{
    int st;
    return child>0 && waitpid(child,&st,0)==child && !st;
}

static int firewall(void)
{
    pid_t p=fork();
    if(!p) {
        execl("/fw/ld-linux-aarch64.so.1","ld","--library-path","/fw","/fw/l1-filter",NULL);
        _exit(127);
    }
    return done(p);
}

static void disk_job(void)
{
    alarm(15);
    assert(!unshare(CLONE_NEWNS) && !mount(NULL,"/",NULL,MS_PRIVATE|MS_REC,NULL));
    assert(!mount("/dev/vda","/root","ext4",MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOATIME,
                  "noload,nodiscard,noinit_itable,errors=remount-ro"));
    assert(!chdir("/root/.diskroot") && !chdir(access("/second",F_OK)?"A":"B"));
    assert(!mount("/policy","run",NULL,MS_BIND,NULL));
    assert(!mount(NULL,"run",NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID,NULL));
    assert(!mount("tmpfs","dev","tmpfs",MS_NOEXEC|MS_NOSUID,"size=64k"));
    assert(!close(open("dev/null",O_CREAT|O_EXCL,0600)));
    assert(!mount("/dev/null","dev/null",NULL,MS_BIND,NULL));
    assert(!mount("tmpfs","tmp","tmpfs",MS_NODEV|MS_NOSUID,"mode=1777,size=8m"));
    assert(!chroot(".") && !chdir("/") && !close_range(3,~0U,0));
    assert(!prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0));
    execl("/bin/bash","bash","/run/probe",NULL);
    _exit(127);
}

static int ready(void)
{
    int d=open("/dev/vda",O_RDONLY),ro=0;
    unsigned char sb[1024];
    if(d<0 || ioctl(d,BLKROGET,&ro) || !ro || pread(d,sb,1024,1024)!=1024 ||
       sb[56]!=0x53 || sb[57]!=0xef || sb[58]!=1 || sb[59] || (sb[96]&4) || close(d))
        return 0;
    int p=fork();
    if(!p)disk_job();
    return done(p);
}

int main(void)
{
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
           !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    assert(tty>=0 && dup2(tty,2)==2 && dup2(tty,1)==1);
    int mod=open("/disk.ko",O_RDONLY);
    assert(mod>=0 && !syscall(SYS_finit_module,mod,"",0) && !close(mod));
    mod=open("/fw/nft_limit.ko",O_RDONLY);
    assert(mod>=0 && !syscall(SYS_finit_module,mod,"",0) && !close(mod));
    int ok=firewall();
    if(ok)dprintf(2,"RULES_OK\n");
    if(ok && ready()) dprintf(2,"SLOT_ACCEPTED\n");
    else dprintf(2,"RAM_RESCUE\n");
    assert(!access("/init",X_OK) && access("/root/.diskroot",F_OK));
    dprintf(2,"RAM_PID1_ALIVE\n");
    reboot(RB_POWER_OFF);
    return 1;
}

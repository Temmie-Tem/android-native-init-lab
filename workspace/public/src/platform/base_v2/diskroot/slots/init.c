/* ARM64 disposable disks only. RAM remains the recovery and install root. */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/capability.h>
#include <linux/fs.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include "archive_filter.h"
#include "tar_worker.inc"

static int device(const char *path,int ro)
{
    int fd=open(path,ro?O_RDONLY:O_RDWR),flag;
    assert(fd>=0 && !ioctl(fd,BLKROGET,&flag) && flag==ro);
    return fd;
}

static void join(pid_t pid,int errors)
{
    int st;
    assert(pid>0 && waitpid(pid,&st,0)==pid && !st && !lseek(errors,0,SEEK_END));
}

static void install(void)
{
    assert(!close(device("/dev/vda",1)) && !close(device("/dev/vdb",0)));
    const char *opt="data=ordered,barrier=1,noinit_itable,nodiscard,errors=remount-ro";
    int flags=MS_NODEV|MS_NOSUID|MS_NOEXEC|MS_NOATIME;
    assert(!mount("/dev/vdb","/root","ext4",flags,opt));
    assert(!mkdir("/root/.diskroot",0700));
    int dir=open("/root/.diskroot",O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    int errors=memfd_create("errors",0);
    assert(dir>=0 && errors>=0);
    for (char name[]="A";name[0]<='B';name[0]++) {
        assert(!mkdirat(dir,"new",0700));
        pid_t p=fork();
        if (!p) {
            assert(!unshare(CLONE_NEWNS) && !mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL));
            assert(!mount("/root/.diskroot/new","/archiver/native",NULL,MS_BIND,NULL));
            assert(dup2(device("/dev/vda",1),0)==0 && dup2(errors,2)==2 &&
                   !chroot("/archiver") && !chdir("/") && !close_range(3,~0U,0));
            execl("/bin/tar","tar","--extract","--file=-","--directory=/native","--numeric-owner",
                  "--same-owner","--same-permissions","--acls","--xattrs","--xattrs-include=*",
                  "--selinux","--delay-directory-restore",NULL);
            _exit(1);
        }
        join(p,errors);
        assert(!syncfs(dir) && !renameat2(dir,"new",dir,name,RENAME_NOREPLACE) && !fsync(dir));
    }
    assert(!syncfs(dir) && !close(dir) && !umount("/root"));
    assert(!mount("/dev/vdb","/root","ext4",flags|MS_RDONLY,"noload"));
    for (int i=0;i<2;i++) {
        assert(!mount(i?"/root/.diskroot/B":"/root/.diskroot/A","/archiver/native",NULL,MS_BIND,NULL));
        int out=device(i?"/dev/vdd":"/dev/vdc",0);
        pid_t p=fork();
        if(!p)_exit(tar_worker(out,errors));
        join(p,errors);
        long size=lseek(out,0,SEEK_CUR);
        assert(size>0 && !fsync(out) && !close(out) && !umount("/archiver/native"));
        dprintf(2,"EXPORT %d %ld\n",i,size);
    }
    assert(!umount("/root"));
    dprintf(2,"RELEASED\n");
}

static void rescue(void)
{
    dprintf(2,"RAM_RESCUE\n");
    reboot(RB_POWER_OFF);
    _exit(1);
}

int main(void)
{
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
           !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    assert(tty>=0 && dup2(tty,2)==2 && dup2(tty,1)==1);
    int mod=open("/disk.ko",O_RDONLY);
    assert(mod>=0 && !syscall(SYS_finit_module,mod,"",0) && !close(mod));
    if (!access("/install",F_OK)) {
        install();
        reboot(RB_POWER_OFF);
        return 1;
    }
    int rw=!access("/rw",F_OK);
    int d=open("/dev/vda",O_RDONLY);
    unsigned char sb[1024];
    if(d<0 || pread(d,sb,1024,1024)!=1024 || sb[58]!=1 || sb[59] || (sb[96]&4)) rescue();
    assert(!close(d) && !close(device("/dev/vda",!rw)));
    if(mount("/dev/vda","/root","ext4",MS_NODEV|MS_NOSUID|MS_NOATIME|(rw?0:MS_RDONLY),
             rw?"data=ordered,barrier=1,noinit_itable,nodiscard,errors=remount-ro":"noload")) rescue();
    if (chdir("/root/.diskroot") || chdir(access("/second",F_OK)?"A":"B") ||
        access("sbin/init",X_OK) || access("var/lib/dpkg/status",R_OK) ||
        !access("/bad-slot",F_OK)) rescue();
    assert(!mount("tmpfs","run","tmpfs",MS_NOSUID|MS_NODEV,"size=16m,mode=0755"));
    assert(!close(open("run/service",O_CREAT|O_EXCL,0500)));
    if(rw){
        assert(!chmod("/tree.deb",0444));
        assert(!close(open("run/tree.deb",O_CREAT|O_EXCL,0644)));
        assert(!mount("/tree.deb","run/tree.deb",NULL,MS_BIND,NULL));
    }
    const char *src[]={"/inittab","/service","/dev","/proc","/sys"};
    const char *dst[]={"etc/inittab","run/service","dev","proc","sys"};
    for(int i=0;i<5;i++)assert(!mount(src[i],dst[i],NULL,MS_BIND,NULL));
    assert(!chroot(".") && !chdir("/"));
    execl("/sbin/init","init",NULL);
    rescue();
}

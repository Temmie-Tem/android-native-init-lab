/* Disposable VM only. No host extraction. The only writable devices in
 * restore mode are the empty target and optional re-export scratch. */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/capability.h>
#include <linux/fs.h>
#include <sched.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include "archive_filter.h"
#include "tar_worker.inc"

static int disk(const char *path,int ro)
{
    int fd=open(path,ro?O_RDONLY:O_RDWR),flag;
    assert(fd>=0 && !ioctl(fd,BLKROGET,&flag) && flag==ro);
    return fd;
}

static void done(pid_t child,int errors)
{
    int status;
    assert(child>0 && waitpid(child,&status,0)==child && !status && !lseek(errors,0,SEEK_END));
}

int main(void)
{
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
           !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_WRONLY|O_NOCTTY);
    assert(tty>=0 && dup2(tty,2)==2);
    int mod=open("/disk.ko",O_RDONLY);
    assert(mod>=0 && !syscall(SYS_finit_module,mod,"",0) && !close(mod));
    assert(!close(disk("/dev/vda",1)));
    if(!access("/restore",F_OK)){
        assert(!close(disk("/dev/vdb",0)));
        assert(!mount("/dev/vdb","/archiver/native","ext4",MS_NODEV|MS_NOSUID|MS_NOEXEC,
                      "noinit_itable,nodiscard,errors=remount-ro"));
        int errors=memfd_create("diagnostics",0);
        pid_t p=fork();
        if(!p){
            assert(dup2(disk("/dev/vda",1),0)==0 && dup2(errors,2)==2 &&
                   !chroot("/archiver") && !chdir("/"));
            execl("/bin/tar","tar","--extract","--file=-","--directory=/native","--numeric-owner",
                  "--same-owner","--same-permissions","--acls","--xattrs","--xattrs-include=*",
                  "--selinux","--delay-directory-restore",NULL);
            _exit(1);
        }
        done(p,errors);
        assert(!umount("/archiver/native"));
        if(!access("/compare",F_OK)){
            assert(!mount("/dev/vdb","/archiver/native","ext4",MS_RDONLY|MS_NODEV|MS_NOSUID|MS_NOEXEC,"noload"));
            int out=disk("/dev/vdc",0);
            p=fork();
            if(!p)_exit(tar_worker(out,errors));
            done(p,errors);
            off_t length=lseek(out,0,SEEK_CUR);
            assert(length>0 && !fsync(out) && !close(out) && !umount("/archiver/native"));
            dprintf(2,"REEXPORT %ld\n",(long)length);
        }
        dprintf(2,"RESTORE UNMOUNTED\n");
        reboot(RB_POWER_OFF);
        return 1;
    }
    assert(!mount("/dev/vda","/root","ext4",MS_RDONLY|MS_NODEV|MS_NOSUID,"noload"));
    assert(!mount("tmpfs","/root/run","tmpfs",MS_NOSUID|MS_NODEV,"size=8m,mode=0755"));
    assert(!close(open("/root/run/service",O_CREAT|O_EXCL,0500)));
    const char *src[]={"/inittab","/service","/dev","/proc","/sys"};
    const char *dst[]={"/root/etc/inittab","/root/run/service","/root/dev","/root/proc","/root/sys"};
    for(int i=0;i<5;i++)assert(!mount(src[i],dst[i],NULL,MS_BIND,NULL));
    assert(!chroot("/root") && !chdir("/"));
    execl("/sbin/init","init",NULL);
    return 1;
}

/* Disposable ARM64 interruption fixture. Feed verified regular-file bytes
 * directly from a read-only virtual drive to exercise the same mutation path. */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static int problem(const char *where,long long got,long long wanted)
{
    dprintf(2,"FAULT %s %lld %lld\n",where,got,wanted);
    return EIO;
}
static int active(void){return 1;}
static void progress_mark(const char *s){dprintf(2,"STEP %s\n",s);}
#include "plant.inc"

int main(void)
{
    assert(getpid()==1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
           !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int tty=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    assert(tty>=0 && dup2(tty,2)==2 && dup2(tty,1)==1);
    int fd=open("/disk.ko",O_RDONLY);
    assert(fd>=0 && !syscall(SYS_finit_module,fd,"",0) && !close(fd));
    fd=open("/inventory",O_RDONLY);
    inventory=mmap(NULL,sizeof(*inventory)*NITEMS,PROT_READ,MAP_PRIVATE,fd,0);
    assert(inventory!=MAP_FAILED && !close(fd));
    int ro=0;
    fd=open("/dev/vda",O_RDONLY);
    assert(fd>=0 && !ioctl(fd,BLKROGET,&ro) && ro==1);
    source_data=mmap(NULL,CONTENT,PROT_READ,MAP_PRIVATE,fd,0);
    assert(source_data!=MAP_FAILED && !close(fd));
    dprintf(2,"BEGIN_INSTALL\n");
    assert(!mount("/dev/vdb","/root","ext4",MS_NOSUID|MS_NODEV|MS_NOEXEC|MS_NOATIME,
                  "data=ordered,barrier=1,nodiscard,noinit_itable,errors=remount-ro"));
    int root=open("/root",O_DIRECTORY|O_RDONLY);
    assert(root>=0 && !plant(root) && !syncfs(root) && !close(root));
    assert(!umount("/root"));
    fd=open("/dev/vdb",O_RDONLY|O_EXCL);
    assert(fd>=0 && !fsync(fd) && !close(fd));
    dprintf(2,"END_INSTALL\n");
    reboot(RB_POWER_OFF);
    return 1;
}

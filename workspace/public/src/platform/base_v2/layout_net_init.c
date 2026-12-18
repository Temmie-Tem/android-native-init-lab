/* Diskless qualification PID1, linked with the existing L1 packet exercise.
 * It is never an input to the board builder. */
#define main network_test
#include "l1_vm_net.c"
#undef main
#include <sys/mount.h>
#include <sys/reboot.h>
#include "vm_setup.h"

int main(void)
{
    if (getpid()!=1) return 1;
    assert(!mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL));
    int fd=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    assert(fd>=0);
    for(int i=0;i<3;i++) assert(dup2(fd,i)==i);
    if(fd>2) close(fd);
    assert(!mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC,NULL));
    assert(!mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NOEXEC,NULL));
    assert(access("/run/net",F_OK)<0 && errno==ENOENT);
    fd=open("/setup",O_WRONLY|O_CREAT|O_EXCL,0500);
    assert(fd>=0 && write(fd,setup_bytes,sizeof setup_bytes)==sizeof setup_bytes && !close(fd));
    assert(network_test()==0);
    reboot(RB_POWER_OFF);
    return 1;
}

/* ARM64 virt-machine fixture only. No handset nodes or recovery controls. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/fs.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
extern int backup_pass(int, const unsigned char *, unsigned);
static int run(void)
{
    if (mount("devtmpfs","/dev","devtmpfs",0,NULL) || mount("sysfs","/sys","sysfs",MS_RDONLY,NULL)) return 1;
    int tty = open("/dev/ttyAMA0", O_RDWR);
    if (tty < 0 || dup2(tty, STDERR_FILENO) < 0) return 2;
    if (tty > 2) close(tty);
    int mod = open("/disk.ko",O_RDONLY|O_CLOEXEC);
    if (mod < 0 || syscall(SYS_finit_module,mod,"",0) || close(mod)) return 3;
    for (int i=0; i<100 && (access("/dev/vda",F_OK) || access("/dev/vport0p1",F_OK)); ++i) usleep(50000);
    int disk = open("/dev/vda", O_RDONLY|O_EXCL|O_NOFOLLOW);
    unsigned long long capacity = 0;
    int ro = 0;
    if (disk < 0 || ioctl(disk,BLKGETSIZE64,&capacity) || capacity != 205576470528ULL ||
        ioctl(disk,BLKROGET,&ro) || ro != 1) return 4;
    unsigned char uuid[16];
    int manifest = open("/expected-uuid",O_RDONLY);
    if (manifest < 0 || read(manifest,uuid,16)!=16 || close(manifest)) return 5;
    int stream = open("/dev/vport0p1",O_WRONLY|O_NOFOLLOW);
    if (stream < 0 || dup2(stream,STDOUT_FILENO)<0) return 6;
    if (stream!=STDOUT_FILENO) close(stream);
    pid_t child=fork();
    if (child<0) return 7;
    if (!child) {
        if (prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0) || setgroups(0,NULL) ||
            setgid(65534) || setuid(65534)) _exit(8);
        _exit(backup_pass(disk,uuid,1) || backup_pass(disk,uuid,2) ? 9 : 0);
    }
    int status;
    if (waitpid(child,&status,0)!=child || !WIFEXITED(status) || WEXITSTATUS(status)) return 10;
    if (ioctl(disk,BLKROGET,&ro) || ro != 1 || close(disk)) return 11;
    if (write(STDOUT_FILENO,"S22BKEND",8)!=8) return 12;
    return 0;
}
int main(void)
{
    int rc=run();
    dprintf(STDERR_FILENO,"BACKUP_MODEL_STATUS %d errno=%d\n",rc,errno);
    reboot(RB_POWER_OFF);
    for (;;) pause();
}

// VM-only initramfs. No module tree, login change or control unit on disk.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <termios.h>
#include <unistd.h>

static int checked(int n, const char *what)
{
    if (n < 0) {
        perror(what);
        exit(1);
    }
    return n;
}

int main(void)
{
    checked(mount("devtmpfs", "/dev", "devtmpfs", 0, NULL), "dev");
    FILE *list = fopen("/modules", "r");
    if (!list) return 1;
    char path[128];
    while (fscanf(list, "%127s", path) == 1) {
        int fd = checked(open(path, O_RDONLY), path);
        checked(syscall(SYS_finit_module, fd, "", 0), path);
        close(fd);
    }
    fclose(list);
    for (int i = 0; i < 200 && access("/dev/vda", F_OK); i++) usleep(50000);
    checked(mount("/dev/vda", "/root", "ext4", MS_NOATIME, NULL), "vda");
    checked(mount("/dev", "/root/dev", NULL, MS_MOVE, NULL), "move dev");
    checked(chdir("/root"), "root");
    checked(mount(".", "/", NULL, MS_MOVE, NULL), "move root");
    checked(chroot("."), "chroot");
    checked(chdir("/"), "cd");
    setenv("PATH", "/usr/sbin:/usr/bin:/sbin:/bin", 1);
    // Private host control channel via an emulated virtconsole.
    if (!checked(fork(), "fork")) {
        int fd = checked(open("/dev/hvc0", O_RDWR | O_NOCTTY), "console");
        struct termios t;
        checked(tcgetattr(fd, &t), "tcgetattr");
        cfmakeraw(&t);
        checked(tcsetattr(fd, TCSANOW, &t), "tcsetattr");
        for (int i = 0; i < 3; i++) checked(dup2(fd, i), "dup");
        close(fd);
        execl("/bin/sh", "sh", "+i", (char *)NULL);
        _exit(1);
    }
    execl("/sbin/init", "init", (char *)NULL);
    perror("init");
    return 1;
}

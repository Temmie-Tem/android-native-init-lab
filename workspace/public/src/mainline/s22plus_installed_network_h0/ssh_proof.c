/* The installed sshd invokes this fixed command as the unprivileged probe user. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/sysmacros.h>
#include <unistd.h>

int main(void)
{
    const char *cmd = getenv("SSH_ORIGINAL_COMMAND");
    const char *connection = getenv("SSH_CONNECTION");
    const char prefix[] = "root-proof ";
    const unsigned long flags = ST_RDONLY | ST_NODEV | ST_NOSUID | ST_NOEXEC;
    struct stat root, init;
    struct statfs fs;
    struct statvfs mount;
    char boot[40], line[256];
    int zero_caps = 0;
    if (!cmd || strncmp(cmd,prefix,sizeof(prefix)-1) ||
        strlen(cmd+sizeof(prefix)-1) != 64 ||
        strspn(cmd+sizeof(prefix)-1,"0123456789abcdef") != 64 ||
        !connection || strlen(connection)>96 ||
        strspn(connection,"0123456789. ")!=strlen(connection) ||
        getuid()!=1000 || geteuid()!=1000 || getgid()!=1000 || getegid()!=1000)
        return 1;
    FILE *status=fopen("/proc/self/status","re");
    if (!status) return 1;
    while (fgets(line,sizeof(line),status))
        if (!strcmp(line,"CapEff:\t0000000000000000\n")) zero_caps=1;
    if (fclose(status) || !zero_caps) return 1;
    FILE *id=fopen("/proc/sys/kernel/random/boot_id","re");
    if (!id || !fgets(boot,sizeof(boot),id) || fclose(id) || strlen(boot)!=37) return 1;
    boot[36]='\0';
    if (stat("/",&root) || stat("/usr/sbin/init",&init) ||
        root.st_dev!=init.st_dev || root.st_ino!=2 || !S_ISREG(init.st_mode) ||
        statfs("/",&fs) || fs.f_type!=EXT4_SUPER_MAGIC ||
        statvfs("/",&mount) || (mount.f_flag & flags)!=flags) return 1;
    printf("G0Q_INSTALLED_SSH1\n%s\n%s\n%u:%u %llu %llu\n1000 1000 0\n%s\n",
           cmd+sizeof(prefix)-1, boot, major(root.st_dev), minor(root.st_dev),
           (unsigned long long)root.st_ino,(unsigned long long)init.st_ino,connection);
    return ferror(stdout) ? 1 : 0;
}

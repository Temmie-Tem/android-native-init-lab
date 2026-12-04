/* Forced SSH command. Extend the installed-root proof with the local service's RAM receipt. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
    if (getuid() != 1000 || geteuid() != 1000 || getgid() != 1000 || getegid() != 1000)
        return 1;
    int fd = open("/run/service-result", O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    struct stat st;
    struct statfs fs;
    struct { pid_t pid; uint8_t digest[32]; } receipt;
    if (fd < 0 || fstat(fd, &st) || fstatfs(fd, &fs) || fs.f_type != TMPFS_MAGIC ||
        !S_ISREG(st.st_mode) || (st.st_mode & 07777) != 0444 || st.st_uid || st.st_gid ||
        st.st_nlink != 1 || st.st_size != sizeof(receipt) ||
        read(fd, &receipt, sizeof(receipt)) != sizeof(receipt) || close(fd) || receipt.pid <= 1)
        return 1;
    pid_t child = fork();
    if (child == 0) {
        execl("/run/net/root_proof", "root_proof", NULL);
        _exit(126);
    }
    if (child < 0) return 1;
    int status;
    pid_t done;
    do { done = waitpid(child, &status, 0); } while (done < 0 && errno == EINTR);
    if (done != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0)
        return 1;
    fputs("M4_SERVICE_SHA256 ", stdout);
    for (size_t i = 0; i < sizeof(receipt.digest); i++) printf("%02x", receipt.digest[i]);
    putchar('\n');
    return fflush(stdout) == EOF;
}

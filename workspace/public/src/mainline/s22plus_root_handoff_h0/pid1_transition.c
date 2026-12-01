/* H0 component. The sealed caller is responsible for root admission, mounting,
 * and arming the independent return child before triggering SysV's re-exec.
 * PID 1 never exits on a synchronous transition error.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void park(const char *stage) __attribute__((noreturn));
static void park(const char *stage)
{
    int saved = errno;
    dprintf(STDERR_FILENO, "G0Q_PID1_PARK %s %d\n", stage, saved);
    for (;;) {
        while (waitpid(-1, NULL, WNOHANG) > 0) {}
        struct timespec pause_time = {1, 0};
        nanosleep(&pause_time, NULL);
    }
}

static int in_window(void)
{
    struct timespec now;
    return !clock_gettime(CLOCK_BOOTTIME, &now) && now.tv_sec < 510;
}

static int protected_mount(int fd, int allow_exec)
{
    struct statvfs fs;
    const unsigned long fixed = ST_RDONLY | ST_NODEV | ST_NOSUID;
    return fstatvfs(fd, &fs) == 0 && (fs.f_flag & fixed) == fixed &&
           !!(fs.f_flag & ST_NOEXEC) == !allow_exec;
}

int main(void)
{
    if (getpid() != 1) return 1;
    if (close_range(3, UINT_MAX, 0)) park("close-fds");
    int root = open("/newroot", O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC);
    if (root < 0 || !protected_mount(root, 0)) park("root-fd");
    int init = openat(root, "usr/sbin/init", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    struct stat root_stat, init_stat;
    if (init < 0 || fstat(root, &root_stat) || fstat(init, &init_stat) ||
        !S_ISREG(init_stat.st_mode) || init_stat.st_dev != root_stat.st_dev ||
        !protected_mount(init, 1)) park("init-fd");
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) park("no-new-privs");
    if (!in_window()) park("root-deadline");
    if (fchdir(root) || mount(".", "/", NULL, MS_MOVE, NULL) || chroot(".") || chdir("/"))
        park("root-move");
    if (close(root)) park("close-root");
    char *const argv[] = {"/sbin/init", NULL};
    char *const env[] = {"PATH=/usr/sbin:/usr/bin:/sbin:/bin", "HOME=/", NULL};
    /* The installed ELF is still held from the prepared per-file exec mount. */
    if (!in_window()) park("exec-deadline");
    execveat(init, "", argv, env, AT_EMPTY_PATH);
    park("installed-exec");
}

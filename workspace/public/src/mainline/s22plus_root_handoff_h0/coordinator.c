/* VM qualification entry. The future physical caller must supply its kernel-
 * bound partition and armed recovery child. No discovery or reboot here. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "witness_socket.h"

static int run(const char *program, char *const args[])
{
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (!pid) {
        char *const env[] = {"PATH=/usr/sbin", NULL};
        execve(program, args, env);
        _exit(127);
    }
    int status;
    while (waitpid(pid, &status, 0) < 0) if (errno != EINTR) return -1;
    return WIFEXITED(status) && !WEXITSTATUS(status) ? 0 : -1;
}

static int same_file(int held, const char *path)
{
    struct stat a, b;
    return !fstat(held, &a) && !stat(path, &b) && a.st_dev == b.st_dev && a.st_ino == b.st_ino;
}

static int deadline_ok(void)
{
    struct timespec now;
    return !clock_gettime(CLOCK_BOOTTIME, &now) && now.tv_sec < 510;
}

static int create_file(const char *path, const char *contents, mode_t mode)
{
    int fd = open(path, O_CREAT | O_EXCL | O_NOFOLLOW | O_WRONLY | O_CLOEXEC, mode);
    if (fd < 0) return -1;
    size_t len = strlen(contents);
    int ok = !len || write(fd, contents, len) == (ssize_t)len;
    return close(fd) || !ok ? -1 : 0;
}

static int freeze(const char *path, int bind, unsigned long flags)
{
    return mount(NULL, path, NULL, MS_REMOUNT | MS_RDONLY | (bind ? MS_BIND : 0) | flags, NULL);
}

#define SAFE (MS_NOSUID | MS_NOEXEC | MS_NODEV)
static int prepare_overlays(void)
{
    const char *etc = "/newroot/etc", *run_dir = "/newroot/run", *dev = "/newroot/dev";
#ifdef G0Q_INSTALLED_NETWORK
    if (mount("/network/accounts", etc, NULL, MS_BIND, NULL) || freeze(etc, 1, SAFE)) return -1;
#else
    if (mount("tmpfs", etc, "tmpfs", SAFE, "size=64k,mode=0755") ||
        create_file("/newroot/etc/inittab", "id:2:initdefault:\nr2:2:once:@/run/g0q-proof\n", 0444) ||
        freeze(etc, 0, SAFE)) return -1;
#endif
    if (mount("tmpfs", run_dir, "tmpfs", SAFE, "size=256k,mode=0755") ||
        create_file("/newroot/run/g0q-proof", "", 0400) ||
        mount("/handoff/witness", "/newroot/run/g0q-proof", NULL, MS_BIND, NULL) ||
        freeze("/newroot/run/g0q-proof", 1, MS_NODEV | MS_NOSUID)) return -1;
#ifdef G0Q_INSTALLED_NETWORK
    if (mkdir("/newroot/run/net",0755) || mount("/network", "/newroot/run/net", NULL, MS_BIND, NULL) ||
        freeze("/newroot/run/net", 1, MS_NODEV | MS_NOSUID)) return -1;
#endif
    /* SysV may create its FIFO and accounting files in RAM. Only console/null
     * are available to PID1. The old observer keeps its original /dev. */
    if (mount("tmpfs", dev, "tmpfs", MS_NOEXEC | MS_NOSUID, "size=64k,mode=0755") ||
        mknod("/newroot/dev/null", S_IFCHR | 0666, makedev(1, 3)) ||
        mknod("/newroot/dev/console", S_IFCHR | 0600, makedev(5, 1)) ||
#ifdef G0Q_INSTALLED_NETWORK
        mknod("/newroot/dev/urandom", S_IFCHR | 0666, makedev(1, 9)) ||
        mknod("/newroot/dev/zero", S_IFCHR | 0666, makedev(1, 5)) ||
#endif
        freeze(dev, 0, MS_NOSUID | MS_NOEXEC)) return -1;
    if (mount("/proc", "/newroot/proc", NULL, MS_BIND, NULL) ||
        freeze("/newroot/proc", 1, SAFE) ||
        mount("/sys", "/newroot/sys", NULL, MS_BIND, NULL) ||
        freeze("/newroot/sys", 1, SAFE)) return -1;
    return 0;
}

static int direct_child(pid_t pid)
{
    char path[80], line[256];
    snprintf(path, sizeof(path), "/proc/%d/status", pid);
    FILE *file = fopen(path, "re");
    if (!file) return 0;
    int parent = -1;
    while (fgets(line, sizeof(line), file)) {
        if (sscanf(line, "PPid:%d", &parent) == 1) break;
    }
    return !fclose(file) && parent == 1;
}

static int check_witness(int server, int witness, int init, int root)
{
    struct pollfd ready = { .fd = server, .events = POLLIN };
    if (poll(&ready, 1, 10000) != 1 || !deadline_ok()) return -1;
    int fd = accept4(server, NULL, NULL, SOCK_CLOEXEC);
    if (fd < 0) return -1;
    struct ucred peer;
    socklen_t size = sizeof(peer);
    char path[80], byte[2];
    struct pollfd data = { .fd = fd, .events = POLLIN };
    int rc = -1;
    if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &size) || size != sizeof(peer) ||
        peer.uid || peer.gid || peer.pid <= 1 || poll(&data, 1, 1500) != 1 ||
        recv(fd, byte, sizeof(byte), MSG_TRUNC) != 1 || byte[0] != 'W') goto out;
    snprintf(path, sizeof(path), "/proc/%d/exe", peer.pid);
    struct statvfs flags;
    if (!same_file(witness, path) || !direct_child(peer.pid) ||
        !same_file(root, "/proc/1/root") || !same_file(init, "/proc/1/exe") ||
        statvfs("/proc/1/root", &flags) || (flags.f_flag & SAFE) != SAFE ||
        !(flags.f_flag & ST_RDONLY) || !deadline_ok()) goto out;
    if (send(fd, "K", 1, MSG_NOSIGNAL) == 1) rc = 0;
out:
    close(fd);
    return rc;
}

/* The experiment supplies an already-mounted, device-identified root. This
 * harness can exercise a VM image only. It is not a handset launch entry. */
int main(void)
{
    if (getpid() <= 1 || !deadline_ok()) return 1;
    int root = open("/newroot", O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    int init = open("/newroot/usr/sbin/init", O_PATH | O_CLOEXEC | O_NOFOLLOW);
    int witness = open("/handoff/witness", O_PATH | O_CLOEXEC | O_NOFOLLOW);
    int old_init = open("/usr/sbin/init", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    int server = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    struct sockaddr_un address;
    socklen_t size = witness_address(&address);
    if (root < 0 || init < 0 || witness < 0 || old_init < 0 || server < 0 ||
        !same_file(old_init, "/proc/1/exe") || bind(server,(struct sockaddr *)&address,size) ||
        listen(server, 1)) return 2;
    char *const admit[] = {"/handoff/root_admission", NULL};
    char *const view[] = {"/handoff/exec_view", NULL};
    if (run(admit[0], admit) || !deadline_ok() || run(view[0], view) ||
        prepare_overlays() || !deadline_ok()) return 3;
    /* Prepare entirely in a child of the RAM init, and bind a real static ELF
     * directly over its re-exec path. No PID1 shell can exit mid-transition. */
    if (mount("/handoff/pid1_transition", "/usr/sbin/init", NULL, MS_BIND, NULL) ||
        freeze("/usr/sbin/init", 1, MS_NOSUID | MS_NODEV) || !deadline_ok()) return 4;
    pid_t pid = fork();
    if (pid < 0) return 4;
    if (!pid) {
        char *const args[] = {"telinit", "u", NULL}, *const env[] = {"PATH=/usr/sbin", NULL};
        execveat(old_init, "", args, env, AT_EMPTY_PATH);
        _exit(127);
    }
    int status;
    while (waitpid(pid, &status, 0) < 0) if (errno != EINTR) return 4;
    if (!WIFEXITED(status) || WEXITSTATUS(status) || check_witness(server,witness,init,root)) return 5;
    puts("G0Q_HANDOFF_INSTALLED_PID1_CHILD_VERIFIED");
    return 0;
}

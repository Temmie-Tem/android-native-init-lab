/* Disposable ARM64 QEMU only (H0). One RAM bootstrap, installed SysVinit as PID 1,
 * then a RAM shutdown actor. There is no observer, host permit, recovery child or
 * socket to the host. Evidence is one "RV <event> key=value..." line per fact on the
 * VM serial port; the host harness parses and bounds it.
 *
 * Roles of this one static binary:
 *   PID 1 without /run/state  -> bootstrap: admit, mount, check, exec the transition
 *   /run/vm/service           -> started by installed SysVinit (inittab "once")
 *   /run/vm/request           -> started by installed SysVinit (inittab "wait"):
 *                                stop the service, then ask SysVinit to re-exec
 *   PID 1 with /run/state     -> RAM shutdown actor after the SysVinit re-exec
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/magic.h>
#include <linux/stat.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"
#pragma GCC diagnostic pop
#include "case.h"

struct member { const char *path; unsigned mode, size; const char *sha256; };
#include "installed-elf-seal.h"

#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define SAFE (MS_NODEV | MS_NOSUID | MS_NOEXEC)
#define PROTECTED (ST_RDONLY | ST_NODEV | ST_NOSUID | ST_NOEXEC)
#define PF_KTHREAD_FLAG 0x00200000u
/* Section 2 "Writable RAM budget" (VM test input, not a handset requirement). */
#define RUN "/run"
#define SERVICE RUN "/service"
#define LOGS RUN "/logs"
#define RAM RUN "/vm"
#define STATE RUN "/state"
#define WORKER RAM "/guest"
#define RUN_OPTS "size=64k,nr_inodes=32,mode=0755"
#define SERVICE_OPTS "size=128k,nr_inodes=64,mode=0700"
#define LOGS_OPTS "size=64k,nr_inodes=32,mode=0700"
#define DEADLINE_MS 150000ULL
#define SERVICE_PORT 2022
#define ACTOR "ram-shutdown-actor"

static void event(const char *format, ...)
{
    char body[768];
    va_list args;
    va_start(args, format);
    int n = vsnprintf(body, sizeof(body), format, args);
    va_end(args);
    if (n < 0 || (size_t)n >= sizeof(body)) return;
    /* CONFIG_CMDLINE_FORCE selects console=tty0; the serial evidence path is ttyAMA0. */
    int tty = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY | O_CLOEXEC);
    if (tty >= 0) {
        dprintf(tty, "RV %s\n", body);
        close(tty);
    }
}

static _Noreturn void stop_vm(void)
{
    reboot(RB_POWER_OFF);
    for (;;) pause();
}

static _Noreturn void finish(const char *stage, int e, int clean)
{
    event("terminal stage=%s errno=%d clean=%d pid=%d", stage, e, clean, getpid());
    stop_vm();
}

/* Any broken invariant in any role ends the guest with a bounded, failing record. */
static void require(int condition, const char *where)
{
    if (!condition) {
        int e = errno;
        event("unexpected stage=%s errno=%d pid=%d", where, e, getpid());
        finish(where, e, 0);
    }
}

static int read_small(const char *path, char *buf, size_t max, size_t *size)
{
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return errno;
    ssize_t len = read(fd, buf, max);
    int e = len < 0 ? errno : 0;
    close(fd);
    if (!e) *size = len;
    return e;
}

static void g_hash(const void *data, size_t len, uint8_t *digest)
{
    struct s22plus_max77705_runtime_sha256 h;
    s22plus_max77705_runtime_sha256_init(&h);
    s22plus_max77705_runtime_sha256_update(&h, data, len);
    s22plus_max77705_runtime_sha256_final(&h, digest);
}

static int g_equal(const uint8_t *a, const uint8_t *b, size_t len)
{
    return memcmp(a, b, len) == 0;
}

static unsigned long long now_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_BOOTTIME, &ts)) return ULLONG_MAX;
    return ts.tv_sec * 1000ULL + ts.tv_nsec / 1000000;
}

static void sleep_ms(long ms)
{
    struct timespec t = {ms / 1000, (ms % 1000) * 1000000L};
    while (nanosleep(&t, &t) && errno == EINTR) {}
}

static int wait_child(pid_t child, const char *name)
{
    int status;
    pid_t res;
    do { res = waitpid(child, &status, 0); } while (res < 0 && errno == EINTR);
    require(res == child, "wait");
    event("child role=%s pid=%d status=%d", name, child, status);
    return status;
}

static int run(const char *name, const char *path, char *const args[])
{
    pid_t child = fork();
    require(child >= 0, "fork");
    if (!child) {
        execv(path, args);
        _exit(127);
    }
    return wait_child(child, name);
}

static int ready_read(int fd, void *data, size_t size, int ms)
{
    struct pollfd peer = { .fd = fd, .events = POLLIN };
    if (poll(&peer, 1, ms) != 1) return -1;
    return read(fd, data, size) == (ssize_t)size ? 0 : -1;
}

/* ---- A child that holds one reference until it is told to release it ---- */
static pid_t holder;
static int release_fd = -1;

static void release_holder(const char *role)
{
    require(release_fd >= 0 && write(release_fd, "R", 1) == 1 && !close(release_fd), "holder-release");
    release_fd = -1;
    require(wait_child(holder, role) == 0, "holder-wait");
}

/* Barrier: the parent only continues after the child acknowledges the acquired
 * reference. O_EXCL on a block node is a real exclusive bdev claim. */
static int start_holder(const char *path, int flags, int also_cwd, int *held_fd, int *probe)
{
    int barrier[2], release[2];
    require(!pipe2(barrier, O_CLOEXEC) && !pipe2(release, O_CLOEXEC), "holder-pipes");
    holder = fork();
    require(holder >= 0, "holder-fork");
    if (!holder) {
        close(barrier[0]);
        close(release[1]);
        int fd = open(path, flags | O_CLOEXEC);
        int answer[3] = {fd < 0 ? errno : 0, fd, 0};
        if (fd >= 0 && (flags & O_EXCL)) {
            /* A second exclusive open must fail while the claim is held. */
            int second = open(path, flags | O_CLOEXEC);
            answer[2] = second < 0 ? errno : 0;
            if (second >= 0) close(second);
        }
        if (fd >= 0 && also_cwd && chdir(path)) answer[0] = errno;
        if (write(barrier[1], answer, sizeof(answer)) != sizeof(answer)) _exit(125);
        close(barrier[1]);
        char byte;
        if (answer[0]) _exit(1);
        if (read(release[0], &byte, 1) != 1 || byte != 'R') _exit(124);
        if (also_cwd && chdir("/")) _exit(123);
        if (close(fd)) _exit(122);
        _exit(0);
    }
    close(barrier[1]);
    close(release[0]);
    release_fd = release[1];
    int answer[3];
    require(!ready_read(barrier[0], answer, sizeof(answer), 5000) && !close(barrier[0]), "holder-barrier");
    if (answer[0]) {
        close(release_fd);
        release_fd = -1;
        wait_child(holder, "holder-failed");
        return answer[0];
    }
    *held_fd = answer[1];
    if (probe) *probe = answer[2];
    return 0;
}

/* ---- Bootstrap media path (handoff/media.c.inc, instrumented by the harness) ---- */
static int claim_barrier(void)
{
    if (RESIDENT_CASE != HELD_CLAIM && RESIDENT_CASE != CLAIM_RELEASED) return 0;
    int fd = -1, second = 0;
    int error = start_holder("/handoff-part", O_RDONLY | O_EXCL, 0, &fd, &second);
    if (error) return error;
    event("claim pid=%d fd=%d second_exclusive_errno=%d", holder, fd, second);
    require(second == EBUSY, "claim-not-exclusive");
    if (RESIDENT_CASE == CLAIM_RELEASED) release_holder("claim");
    return 0;
}

static const char *media_stage = "identity";
static int handoff_module_ok;

static void report_digest(const uint8_t *digest)
{
    char buf[65];
    for (size_t i = 0; i < 32; i++) snprintf(buf + 2*i, 3, "%02x", digest[i]);
    event("digest sha256=%s", buf);
}

#include "resident-media.inc"

/* ---- Shared state in the precreated parent-/run record ---- */
struct identity {
    unsigned long long dev, root, init, mount_id, exec_mount_id;
};

static struct state {
    struct identity installed;
    unsigned long long ram_dev, writes, guest_dev, guest_ino;
    pid_t service;
    int settled, stopped, work_errno;
    char stage[32];
} state;

static void save(const char *path)
{
    int fd = open(path, O_WRONLY | O_NOFOLLOW | O_CLOEXEC);
    require(fd >= 0 && pwrite(fd, &state, sizeof(state), 0) == sizeof(state) && !close(fd), "save-state");
}

static void load(const char *path)
{
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    require(fd >= 0 && read(fd, &state, sizeof(state)) == sizeof(state) && !close(fd), "load-state");
}

static struct identity installed_identity(const char *root, const char *init)
{
    struct statx r, i;
    unsigned int mask = STATX_INO | STATX_MNT_ID;
    require(!statx(AT_FDCWD, root, 0, mask, &r) && !statx(AT_FDCWD, init, 0, mask, &i) &&
            (r.stx_mask & i.stx_mask & mask) == mask &&
            r.stx_dev_major == i.stx_dev_major && r.stx_dev_minor == i.stx_dev_minor,
            "installed-identity");
    return (struct identity){makedev(r.stx_dev_major, r.stx_dev_minor), r.stx_ino, i.stx_ino,
                             r.stx_mnt_id, i.stx_mnt_id};
}

static void mount_identity(const char *phase, struct identity id)
{
    event("mount phase=%s dev=%llu root=%llu init=%llu id=%llu exec_id=%llu",
          phase, id.dev, id.root, id.init, id.mount_id, id.exec_mount_id);
}

static void copy_file(const char *from, const char *to)
{
    int in = open(from, O_RDONLY | O_CLOEXEC);
    int out = open(to, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0555);
    require(in >= 0 && out >= 0, "copy-open");
    char data[4096];
    ssize_t n;
    while ((n = read(in, data, sizeof(data))) > 0)
        require(write(out, data, n) == n, "copy-write");
    require(n == 0 && !close(in) && !close(out), "copy-close");
}

static void create(const char *path, const void *value, size_t size)
{
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    require(fd >= 0 && write(fd, value, size) == (ssize_t)size && !close(fd), "create");
}

static void sample(const char *phase, const char *path, const char *pool)
{
    struct statvfs v;
    require(!statvfs(path, &v), "capacity");
    event("capacity phase=%s pool=%s unit=%lu blocks=%lu free=%lu inodes=%lu ifree=%lu",
          phase, pool, v.f_frsize, v.f_blocks, v.f_bavail, v.f_files, v.f_favail);
}

static void samples(const char *phase)
{
    sample(phase, RUN, "run");
    sample(phase, SERVICE, "service");
    sample(phase, LOGS, "logs");
}

/* Fields 5 and 7 of /sys/class/block/<disk>/stat: write I/Os and sectors written. */
static unsigned long long disk_writes(const char *path)
{
    FILE *f = fopen(path, "re");
    unsigned long long reads, merged, sectors, ticks, written, wmerged, wsectors;
    require(f && fscanf(f, "%llu %llu %llu %llu %llu %llu %llu", &reads, &merged, &sectors, &ticks, &written,
                        &wmerged, &wsectors) == 7 && !fclose(f), "disk-stats");
    return written + wsectors;
}

static unsigned ext4_mounts(const char *mountinfo)
{
    FILE *f = fopen(mountinfo, "re");
    require(f != NULL, "ext4-count");
    char *line = NULL;
    size_t cap = 0;
    unsigned count = 0;
    while (getline(&line, &cap, f) > 0) count += strstr(line, " - ext4 ") != NULL;
    free(line);
    require(!fclose(f), "ext4-count-close");
    return count;
}

static _Noreturn void refuse(const char *stage, int e)
{
    /* Zero installed proof: no ext4 superblock stayed mounted and no exec happened. */
    event("refusal stage=%s errno=%d ext4_mounts=%u", stage, e, ext4_mounts("/proc/self/mountinfo"));
    finish(stage, e, 0);
}

/* ---- Bootstrap (RAM PID 1) ---- */
static void overlays(void)
{
    const char *etc = "/newroot/etc";
    require(!mount("tmpfs", etc, "tmpfs", SAFE, "size=64k,nr_inodes=32,mode=0755"), "etc-mount");
    static const char inittab[] = "id:2:initdefault:\n"
                                  "sv:2:once:@" RAM "/service\n"
                                  "sd:2:wait:@" RAM "/request\n";
    create("/newroot/etc/inittab", inittab, sizeof(inittab) - 1);
    require(!mount(NULL, etc, NULL, MS_REMOUNT | MS_RDONLY | SAFE, NULL), "etc-freeze");
    require(!mount("tmpfs", "/newroot/run", "tmpfs", SAFE, RUN_OPTS) &&
            !mkdir("/newroot" SERVICE, 0700) && !mkdir("/newroot" LOGS, 0700) && !mkdir("/newroot" RAM, 0700),
            "run-mount");
    require(!mount("tmpfs", "/newroot" SERVICE, "tmpfs", SAFE, SERVICE_OPTS) &&
            !mount("tmpfs", "/newroot" LOGS, "tmpfs", SAFE, LOGS_OPTS), "run-submounts");
    /* Preallocated parent-/run shutdown record: in-place writes need no new block. */
    static const char zero[4096];
    create("/newroot" STATE, zero, sizeof(zero));
    /* Separately identified, sealed RAM shutdown image (outside the writable budget). */
    require(!mount("tmpfs", "/newroot" RAM, "tmpfs", MS_NODEV | MS_NOSUID, "size=4m,nr_inodes=32,mode=0755"),
            "ram-image");
    require(!mkdir("/newroot" RAM "/old", 0700) && !mkdir("/newroot" RAM "/proc", 0700) &&
            !mkdir("/newroot" RAM "/dev", 0700), "shutdown-layout");
    copy_file("/init", "/newroot" WORKER);
    require(!symlink("guest", "/newroot" RAM "/service") && !symlink("guest", "/newroot" RAM "/request"),
            "service-entry");
    require(!mount(NULL, "/newroot" RAM, NULL, MS_REMOUNT | MS_RDONLY | MS_NODEV | MS_NOSUID, NULL), "ram-freeze");
    struct stat guest;
    require(!stat("/newroot" WORKER, &guest), "guest-identity");
    state.guest_dev = guest.st_dev;
    state.guest_ino = guest.st_ino;

    const char *ram_dev = "/newroot" RAM "/dev";
    require(!mount("tmpfs", ram_dev, "tmpfs", MS_NOSUID | MS_NOEXEC, "size=4k,nr_inodes=8,mode=0755") &&
            !mknod("/newroot" RAM "/dev/console", S_IFCHR | 0600, makedev(5, 1)) &&
            !mknod("/newroot" RAM "/dev/ttyAMA0", S_IFCHR | 0600, makedev(204, 64)), "ram-console");
    const char *dev = "/newroot/dev";
    require(!mount("tmpfs", dev, "tmpfs", MS_NOSUID | MS_NOEXEC, "size=64k,nr_inodes=16,mode=0755") &&
            !mknod("/newroot/dev/console", S_IFCHR | 0600, makedev(5, 1)) &&
            !mknod("/newroot/dev/ttyAMA0", S_IFCHR | 0600, makedev(204, 64)) &&
            !mknod("/newroot/dev/null", S_IFCHR | 0666, makedev(1, 3)) &&
            !mknod("/newroot/dev/zero", S_IFCHR | 0666, makedev(1, 5)) &&
            !mknod("/newroot/dev/urandom", S_IFCHR | 0666, makedev(1, 9)) &&
            !mount(NULL, dev, NULL, MS_REMOUNT | MS_RDONLY | MS_NOSUID | MS_NOEXEC, NULL), "dev-mount");
    int con = open("/newroot/dev/null", O_RDWR | O_CLOEXEC);
    require(con > 2 && dup2(con, 0) == 0 && dup2(con, 1) == 1 && dup2(con, 2) == 2 && !close(con), "stdio");
    require(!umount("/dev") && !mount("/proc", "/newroot/proc", NULL, MS_MOVE, NULL) &&
            !mount("/sys", "/newroot/sys", NULL, MS_MOVE, NULL), "early-mount-move");
}

static void bootstrap(void)
{
    struct stat tmp;
    require(!stat("/", &tmp), "bootstrap");
    state.ram_dev = tmp.st_dev;
    require(!mount(NULL, "/", NULL, MS_PRIVATE | MS_REC, NULL) &&
            !mount("proc", "/proc", "proc", SAFE, NULL) &&
            !mount("sysfs", "/sys", "sysfs", SAFE, NULL) &&
            !mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL), "early-mounts");
    char buf[64];
    size_t len;
    require(!read_small("/proc/sys/kernel/random/boot_id", buf, sizeof(buf)-1, &len) && len == 37, "boot-id");
    buf[36] = 0;
    event("boot id=%s case=%s ram_dev=%llu", buf, RESIDENT_CASE_NAME, (unsigned long long)state.ram_dev);
    int module = open("/disk.ko", O_RDONLY | O_CLOEXEC);
    require(module >= 0, "module-open");
    int rc = syscall(SYS_finit_module, module, "", 0);
    int e = rc ? errno : 0;
    require(!close(module), "module-close");
    event("module errno=%d", e);
    if (e) refuse("module", e);
    handoff_module_ok = 1;
    /* Baseline before the media open, digest, mount and checkers: all of them are covered. */
    state.writes = disk_writes("/sys/class/block/vda/stat");
    event("disk_baseline writes=%llu", state.writes);
    e = physical_mount_root();
    if (RESIDENT_CASE == HELD_CLAIM && release_fd >= 0) {
        /* The claim was held through the real mount attempt; release it only now. */
        event("claim_held_through stage=%s errno=%d", media_stage, e);
        release_holder("claim");
    }
    require(!unlink("/handoff-part") || errno == ENOENT, "remove-block-node");
    if (e) refuse(media_stage, e);
    struct identity id = installed_identity("/newroot", "/newroot/usr/sbin/init");
    require(!physical_post_media(id.dev), "mount-device");
    mount_identity("mounted", id);

    char *const admit[] = {"/root_admission", NULL};
    if (run("tree", admit[0], admit)) refuse("tree", ECANCELED);
    char *const views[] = {"/exec_view", NULL};
    if (run("exec-view", views[0], views)) refuse("exec-view", ECANCELED);
    state.installed = installed_identity("/newroot", "/newroot/usr/sbin/init");
    mount_identity("prepared", state.installed);
    unsigned long long bootstrap_writes = disk_writes("/sys/class/block/vda/stat") - state.writes;
    overlays();
    save("/newroot" STATE);
    event("transition ext4_mounts=%u writes=%llu", ext4_mounts("/newroot/proc/self/mountinfo"), bootstrap_writes);
    char *const args[] = {"/pid1_transition", NULL};
    execv(args[0], args);
    refuse("transition-exec", errno);
}

/* ---- Installed-side audits ---- */
static int kernel_thread(pid_t pid)
{
    char path[64], buf[512];
    size_t len;
    snprintf(path, sizeof(path), "/proc/%d/stat", pid);
    if (read_small(path, buf, sizeof(buf)-1, &len)) return -1;
    buf[len] = 0;
    char *close_paren = strrchr(buf, ')');
    unsigned flags;
    char st;
    int ppid;
    if (!close_paren || sscanf(close_paren + 1, " %c %d %*d %*d %*d %*d %u", &st, &ppid, &flags) != 3) return -1;
    return !!(flags & PF_KTHREAD_FLAG);
}

/* Count file-backed mappings whose backing device is dev. */
static unsigned mappings_on(pid_t pid, unsigned long long dev)
{
    char path[64], *line = NULL;
    size_t cap = 0;
    unsigned count = 0;
    snprintf(path, sizeof(path), "/proc/%d/maps", pid);
    FILE *f = fopen(path, "re");
    if (!f) return 0;
    while (getline(&line, &cap, f) > 0) {
        unsigned maj, min;
        unsigned long long ino;
        if (sscanf(line, "%*s %*s %*s %x:%x %llu", &maj, &min, &ino) == 3 && ino && makedev(maj, min) == dev)
            count++;
    }
    free(line);
    fclose(f);
    return count;
}

/* Every fd of pid: no block device. Counts sockets and fds on the RAM root. */
static unsigned audit_fds(pid_t pid, int log_targets, unsigned *ram_fds)
{
    char folder[64], path[320], target[192];
    unsigned sockets = 0;
    snprintf(folder, sizeof(folder), "/proc/%d/fd", pid);
    DIR *fds = opendir(folder);
    require(fds != NULL, "audit-fds");
    struct dirent *entry;
    while ((entry = readdir(fds))) {
        if (entry->d_name[0] == '.') continue;
        if (pid == getpid() && atoi(entry->d_name) == dirfd(fds)) continue;
        snprintf(path, sizeof(path), "%s/%s", folder, entry->d_name);
        ssize_t n = readlink(path, target, sizeof(target)-1);
        if (n < 0 && errno == ENOENT) continue;
        require(n > 0 && n < (ssize_t)sizeof(target)-1, "audit-fd-target");
        target[n] = 0;
        struct stat st;
        if (stat(path, &st)) { require(errno == ENOENT, "audit-fd-stat"); continue; }
        require(!S_ISBLK(st.st_mode), "audit-fd-block");
        *ram_fds += st.st_dev == state.ram_dev;
        sockets += S_ISSOCK(st.st_mode);
        if (log_targets) event("pid1_fd fd=%s target=%s", entry->d_name, target);
    }
    require(!closedir(fds), "audit-fds-close");
    return sockets;
}

/* After exec: every live task's root and cwd; for user tasks also mount namespace,
 * exe, file mappings and fds. A reference on the RAM root is an old-root holder. */
static void audit_tasks(void)
{
    struct stat own_ns;
    require(!stat("/proc/1/ns/mnt", &own_ns), "audit-own-ns");
    DIR *proc = opendir("/proc");
    require(proc != NULL, "audit-proc");
    struct dirent *entry;
    unsigned users = 0, kernel = 0, kernel_ram_root = 0, unexpected = 0, sockets = 0, ram_maps = 0;
    unsigned old_holders = 0, not_installed = 0;
    while ((entry = readdir(proc))) {
        if (entry->d_name[0] < '0' || entry->d_name[0] > '9') continue;
        pid_t pid = atoi(entry->d_name);
        int kt = kernel_thread(pid);
        if (kt < 0) continue; /* exited during the scan */
        char path[64];
        struct stat root, cwd, exe, ns;
        snprintf(path, sizeof(path), "/proc/%d/root", pid);
        int have_root = !stat(path, &root);
        snprintf(path, sizeof(path), "/proc/%d/cwd", pid);
        int have_cwd = !stat(path, &cwd);
        if (kt) {
            /* Kernel threads: root and cwd only (no mm, no own files). */
            kernel++;
            kernel_ram_root += (have_root && root.st_dev == state.ram_dev) || (have_cwd && cwd.st_dev == state.ram_dev);
            continue;
        }
        if (!have_root) continue; /* exited */
        require(have_cwd, "audit-task-cwd");
        snprintf(path, sizeof(path), "/proc/%d/exe", pid);
        require(!stat(path, &exe), "audit-task-exe");
        snprintf(path, sizeof(path), "/proc/%d/ns/mnt", pid);
        require(!stat(path, &ns), "audit-mount-ns");
        unsigned ram_fds = 0, maps = mappings_on(pid, state.ram_dev);
        sockets += audit_fds(pid, pid == 1, &ram_fds);
        ram_maps += maps;
        old_holders += root.st_dev == state.ram_dev || cwd.st_dev == state.ram_dev || exe.st_dev == state.ram_dev ||
                       ram_fds || maps;
        not_installed += ns.st_ino != own_ns.st_ino || root.st_dev != state.installed.dev ||
                         root.st_ino != state.installed.root || cwd.st_dev != state.installed.dev;
        int init = pid == 1 && exe.st_dev == state.installed.dev && exe.st_ino == state.installed.init;
        int guest = pid != 1 && exe.st_dev == state.guest_dev && exe.st_ino == state.guest_ino;
        unexpected += !init && !guest;
        users++;
    }
    require(!closedir(proc), "audit-proc-close");
    event("audit users=%u kernel=%u kernel_ram_root=%u old_holders=%u not_installed=%u unexpected=%u sockets=%u "
          "ram_maps=%u", users, kernel, kernel_ram_root, old_holders, not_installed, unexpected, sockets, ram_maps);
    require(!old_holders && !kernel_ram_root && !not_installed && !unexpected && !sockets && !ram_maps &&
            users >= 2, "audit-tasks");
}

static void audit_mounts(void)
{
    FILE *f = fopen("/proc/self/mountinfo", "re");
    require(f != NULL, "mountinfo");
    char *line = NULL;
    size_t cap = 0;
    unsigned roots = 0, binds = 0, total = 0, tmpfs = 0;
    while (getline(&line, &cap, f) > 0) {
        unsigned long long id;
        unsigned int maj, min;
        char root[256], target[256];
        require(sscanf(line, "%llu %*u %u:%u %255s %255s", &id, &maj, &min, root, target) == 5, "mountinfo-row");
        char *type = strstr(line, " - ");
        require(type != NULL, "mountinfo-fstype");
        total++;
        tmpfs += !strncmp(type, " - tmpfs ", 9);
        if (strncmp(type, " - ext4 ", 8)) continue;
        require(makedev(maj, min) == state.installed.dev, "unexpected-ext4");
        if (!strcmp(root, "/")) {
            require(!strcmp(target, "/") && id == state.installed.mount_id &&
                    (strstr(type, ",norecovery") || strstr(type, ",noload")), "moved-mount");
            roots++;
        } else {
            require(!strcmp(root, target), "exec-bind-root");
            unsigned known = 0;
            for (size_t i = 0; i < COUNT(members); i++) known += !strcmp(target + 1, members[i].path);
            require(known == 1, "unexpected-exec-bind");
            binds++;
        }
    }
    require(!ferror(f) && !fclose(f) && roots == 1 && binds == COUNT(members), "mountinfo-count");
    free(line);
    struct statvfs flags;
    require(!statvfs("/", &flags) && (flags.f_flag & PROTECTED) == PROTECTED, "root-flags");
    event("views roots=%u binds=%u flags=%lu mounts=%u tmpfs=%u", roots, binds, flags.f_flag & PROTECTED,
          total, tmpfs);
}

/* ---- Service: a listener with a runtime directory, a state record and a TCP bind ---- */
struct start_report { int step, error; };
enum { STEP_NONE, STEP_MKDIR, STEP_STATE, STEP_BIND, STEP_READY };
static const char *const step_names[] = {"none", "mkdir", "state-write", "bind", "ready"};

/* Child: create its runtime objects, then bind; report ready only after all succeed. */
static _Noreturn void listener_child(int report, int stop)
{
    struct start_report r = {STEP_MKDIR, 0};
    int fd = -1;
    if (mkdir(SERVICE "/sshd", 0700)) r.error = errno;
    if (!r.error) {
        r.step = STEP_STATE;
        char page[4096];
        memset(page, 'L', sizeof(page));
        int f = open(SERVICE "/sshd/listener.state", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
        if (f < 0) r.error = errno;
        else {
            ssize_t n = write(f, page, sizeof(page));
            if (n != sizeof(page)) r.error = n < 0 ? errno : EIO;
            close(f);
        }
    }
    if (!r.error) {
        r.step = STEP_BIND;
        struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(SERVICE_PORT),
                                   .sin_addr = {htonl(INADDR_ANY)}};
        fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
        if (fd < 0 || bind(fd, (void *)&addr, sizeof(addr)) || listen(fd, 1)) r.error = errno;
    }
    if (!r.error) r.step = STEP_READY;
    if (write(report, &r, sizeof(r)) != sizeof(r)) _exit(125);
    if (r.error) _exit(r.error & 0x7f);
    char byte;
    if (ready_read(stop, &byte, 1, 60000) || byte != 'S' || close(fd)) _exit(124);
    _exit(0);
}

static pid_t listener_pid;
static int listener_stop = -1;

static struct start_report start_listener(void)
{
    int report[2], stop[2];
    require(!pipe2(report, O_CLOEXEC) && !pipe2(stop, O_CLOEXEC), "listener-pipes");
    listener_pid = fork();
    require(listener_pid >= 0, "listener-fork");
    if (!listener_pid) {
        close(report[0]);
        close(stop[1]);
        listener_child(report[1], stop[0]);
    }
    close(report[1]);
    close(stop[0]);
    struct start_report r;
    require(!ready_read(report[0], &r, sizeof(r), 5000) && !close(report[0]), "listener-report");
    listener_stop = stop[1];
    if (r.error) {
        close(listener_stop);
        listener_stop = -1;
        int status = wait_child(listener_pid, "listener");
        require(WIFEXITED(status) && WEXITSTATUS(status) == (r.error & 0x7f), "listener-status");
        listener_pid = 0;
    }
    return r;
}

static void stop_listener(void)
{
    if (!listener_pid) return;
    require(write(listener_stop, "S", 1) == 1 && !close(listener_stop), "listener-stop");
    require(wait_child(listener_pid, "listener") == 0, "listener-reap");
    listener_pid = 0;
}

static void exhaust_service_pool(void)
{
    int report[2];
    require(!pipe2(report, O_CLOEXEC), "filler-pipe");
    pid_t p = fork();
    require(p >= 0, "filler-fork");
    if (!p) {
        int r[2] = {0, 0};
        if (RESIDENT_CASE == RUN_BYTES) {
            /* One file, written until the byte limit refuses it. */
            int f = open(SERVICE "/allocation", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
            char page[4096];
            memset(page, 'B', sizeof(page));
            for (unsigned i = 0; f >= 0 && i < 64; i++) {
                ssize_t n = write(f, page, sizeof(page));
                if (n < 0) { r[0] = errno; break; }
                if (n != sizeof(page)) { r[0] = EIO; break; }
                r[1]++;
            }
            if (f < 0) r[0] = errno;
            else close(f);
        } else {
            /* Empty files until the inode limit refuses one. */
            for (unsigned i = 0; i < 128; i++) {
                char path[64];
                snprintf(path, sizeof(path), SERVICE "/inode-%u", i);
                int f = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
                if (f < 0) { r[0] = errno; break; }
                close(f);
                r[1]++;
            }
        }
        if (write(report[1], r, sizeof(r)) != sizeof(r)) _exit(125);
        _exit(0);
    }
    close(report[1]);
    int r[2];
    require(!ready_read(report[0], r, sizeof(r), 5000) && !close(report[0]), "filler-report");
    require(wait_child(p, "filler") == 0, "filler-reap");
    event("exhaustion kind=%s errno=%d objects=%d", RESIDENT_CASE == RUN_BYTES ? "bytes" : "inodes", r[0], r[1]);
}

static void resident_log_workload(void);
#include "log_ring.inc"

static void service(void)
{
    sigset_t term;
    sigemptyset(&term);
    sigaddset(&term, SIGTERM);
    require(!sigprocmask(SIG_BLOCK, &term, NULL), "service-signals");
    require(getppid() == 1 && now_ms() < DEADLINE_MS, "service-parent");
    load(STATE);
    state.service = getpid();
    struct identity after = installed_identity("/proc/1/root", "/proc/1/exe");
    struct statvfs flags;
    require(!statvfs("/proc/1/root", &flags), "post-exec-flags");
    require(!memcmp(&after, &state.installed, sizeof(after)) && !physical_post_media(after.dev), "post-exec-join");
    mount_identity("installed", after);
    /* Same tuple as handoff/post_result.h: device, root inode, init inode, flags. */
    event("join dev=%llu root=%llu init=%llu flags=%lu", after.dev, after.root, after.init,
          flags.f_flag & PROTECTED);
    audit_mounts();
    audit_tasks();
    event("service pid=%d parent=%d", getpid(), getppid());
    samples("startup");

    struct start_report r = {STEP_NONE, 0};
    if (RESIDENT_CASE == RUN_BYTES || RESIDENT_CASE == RUN_INODES) {
        exhaust_service_pool();
        samples("refused");
        r = start_listener();
        snprintf(state.stage, sizeof(state.stage), "%s", RESIDENT_CASE == RUN_BYTES ? "run-bytes" : "run-inodes");
        state.work_errno = r.error;
        samples("after");
    } else {
        r = start_listener();
        require(!r.error, "listener-start");
        samples("ready");
        if (RESIDENT_CASE == LOG_GROWTH || RESIDENT_CASE == LOG_FULL) resident_log_workload(); /* samples peak */
        else samples("peak");
    }
    event("work stage=%s errno=%d ready=%d bound=%d failed_step=%s", state.stage[0] ? state.stage : "service",
          r.error, r.step == STEP_READY, r.step == STEP_READY, step_names[r.error ? r.step : STEP_NONE]);
    state.settled = 1;
    save(STATE);
    /* Wait to be stopped by the shutdown request, then release what this service holds. */
    struct timespec limit = {60, 0};
    int sig = sigtimedwait(&term, NULL, &limit);
    require(sig == SIGTERM, "service-stop-signal");
    stop_listener();
    load(STATE);
    state.stopped = 1;
    save(STATE);
    _exit(0);
}

/* ---- Shutdown request (installed side): stop service, then SysV re-exec into RAM ---- */
static void request_shutdown(void)
{
    require(getppid() == 1, "request-parent");
    unsigned long long until = now_ms() + 60000;
    for (;;) {
        load(STATE);
        if (state.settled) break;
        require(now_ms() < until, "service-readiness-timeout");
        sleep_ms(50);
    }
    pid_t service_pid = state.service;
    require(service_pid > 1 && !kill(service_pid, SIGTERM), "service-term");
    /* ESRCH only once installed init has reaped the exited service. */
    until = now_ms() + 5000;
    while (!kill(service_pid, 0)) {
        require(now_ms() < until, "service-not-reaped");
        sleep_ms(20);
    }
    require(errno == ESRCH, "service-reap-errno");
    load(STATE);
    require(state.stopped, "service-not-stopped");
    event("service_reaped pid=%d stopped=%d by=installed-init", service_pid, state.stopped);
    samples("shutdown");
    /* The precreated shutdown state and a new parent-/run object remain usable. */
    char page[4096];
    memset(page, 'S', sizeof(page));
    create(RUN "/shutdown-request", page, sizeof(page));
    save(STATE);
    event("shutdown_state usable=1 writes=%llu", disk_writes("/sys/class/block/vda/stat") - state.writes);
    int init = open("/usr/sbin/init", O_RDONLY | O_CLOEXEC);
    require(init >= 0 && !mount(WORKER, "/usr/sbin/init", NULL, MS_BIND, NULL), "shutdown-reexec-bind");
    /* telinit sends a local SysV initctl FIFO request. There is no host control channel. */
    char *const args[] = {"telinit", "u", NULL};
    char *const env[] = {"PATH=/usr/sbin", NULL};
    execveat(init, "", args, env, AT_EMPTY_PATH);
    require(0, "telinit");
}

/* ---- RAM shutdown actor (PID 1 after the SysV re-exec) ---- */
struct reference { pid_t pid; char kind[16]; };

/* Every task's root, cwd, fds and file mappings on dev. */
static unsigned scan_holders(unsigned long long dev, struct reference *found, unsigned max)
{
    DIR *proc = opendir("/proc");
    require(proc != NULL, "holder-scan");
    struct dirent *entry;
    unsigned n = 0;
    while ((entry = readdir(proc))) {
        if (entry->d_name[0] < '0' || entry->d_name[0] > '9') continue;
        pid_t pid = atoi(entry->d_name);
        char path[96];
        struct stat st;
        static const char *const kinds[] = {"root", "cwd"};
        for (unsigned k = 0; k < 2; k++) {
            snprintf(path, sizeof(path), "/proc/%d/%s", pid, kinds[k]);
            if (!stat(path, &st) && st.st_dev == dev && n < max) {
                found[n].pid = pid;
                snprintf(found[n++].kind, sizeof(found[0].kind), "%s", kinds[k]);
            }
        }
        snprintf(path, sizeof(path), "/proc/%d/fd", pid);
        DIR *fds = opendir(path);
        if (!fds) continue;
        struct dirent *fd;
        while ((fd = readdir(fds))) {
            if (fd->d_name[0] < '0' || fd->d_name[0] > '9') continue;
            int number = atoi(fd->d_name);
            if (pid == getpid() && number == dirfd(fds)) continue;
            snprintf(path, sizeof(path), "/proc/%d/fd/%d", pid, number);
            if (!stat(path, &st) && st.st_dev == dev && n < max) {
                found[n].pid = pid;
                snprintf(found[n++].kind, sizeof(found[0].kind), "fd%d", number);
            }
        }
        closedir(fds);
        if (mappings_on(pid, dev) && n < max) {
            found[n].pid = pid;
            snprintf(found[n++].kind, sizeof(found[0].kind), "maps");
        }
    }
    closedir(proc);
    for (unsigned i = 0; i < n; i++) event("holder pid=%d ref=%s", found[i].pid, found[i].kind);
    return n;
}

static void shutdown_vm(void)
{
    require(!close_range(3, UINT_MAX, 0), "actor-close-fds");
    /* Reap SysV's former children (telinit, the re-exec state writer) before teardown. */
    unsigned reaped = 0, killed = 0;
    unsigned long long until = now_ms() + 3000;
    for (;;) {
        pid_t p = waitpid(-1, NULL, WNOHANG);
        if (p > 0) { reaped++; continue; }
        if (p < 0 && errno == ECHILD) break;
        if (now_ms() >= until) {
            require(!kill(-1, SIGKILL) || errno == ESRCH, "actor-kill");
            killed = 1;
            until = now_ms() + 3000;
        }
        sleep_ms(20);
    }
    load(STATE);
    require(now_ms() < DEADLINE_MS && !chdir(RAM) && !syscall(SYS_pivot_root, ".", "old") && !chdir("/") &&
            !mount("proc", "/proc", "proc", SAFE, NULL), "ram-pivot");
    struct stat st, exe, prior;
    require(!stat("/", &st) && !stat("/proc/1/exe", &exe) && !stat("/old", &prior) &&
            st.st_dev == exe.st_dev && exe.st_dev == state.guest_dev && prior.st_dev == state.installed.dev,
            "ram-owner");
    unsigned installed_maps = mappings_on(1, state.installed.dev);
    event("shutdown_actor pid=1 ram_dev=%llu installed_dev=%llu installed_maps=%u reaped=%u killed=%u",
          (unsigned long long)st.st_dev, (unsigned long long)prior.st_dev, installed_maps, reaped, killed);
    require(!installed_maps && !killed, "actor-installed-mapping");
    unsigned long long writes = disk_writes("/old/sys/class/block/vda/stat");
    event("disk_writes count=%llu baseline=%llu", writes - state.writes, state.writes);
    require(writes == state.writes, "disk-write-spill");
    int fd = open("/old" STATE, O_WRONLY | O_CLOEXEC);
    require(fd >= 0 && pwrite(fd, "F", 1, 0) == 1 && !close(fd), "shutdown-state");

    /* Child mounts, in reverse dependency order. */
    unsigned removed = 0;
    require(!umount("/old/usr/sbin/init"), "shutdown-reexec-unmount");
    removed++;
    for (size_t i = COUNT(members); i > 0; i--) {
        char path[256];
        snprintf(path, sizeof(path), "/old/%s", members[i-1].path);
        require(!umount(path), "exec-unmount");
        removed++;
    }
    static const char *const overlays[] = {"/old/dev", "/old/sys", "/old/proc", "/old" SERVICE, "/old" LOGS,
                                           "/old/run", "/old/etc"};
    for (size_t i = 0; i < COUNT(overlays); i++) {
        require(!umount(overlays[i]), "overlay-unmount");
        removed++;
    }
    event("child_mounts removed=%u ext4_views=%u", removed, ext4_mounts("/proc/self/mountinfo"));

    int teardown = RESIDENT_CASE == TEARDOWN_BUSY || RESIDENT_CASE == TEARDOWN_CLEAN;
    if (teardown) {
        int held = -1;
        require(!start_holder("/old/usr", O_RDONLY | O_DIRECTORY, 1, &held, NULL), "teardown-hold");
        event("teardown_holder pid=%d fd=%d cwd=/old/usr dev=%llu", holder, held, state.installed.dev);
        if (RESIDENT_CASE == TEARDOWN_CLEAN) release_holder("teardown-holder");
    }
    struct reference found[16];
    unsigned before = scan_holders(state.installed.dev, found, COUNT(found));
    int e = umount("/old") ? errno : 0;
    event("unmount errno=%d holders_before=%u", e, before);
    if (e) {
        unsigned identified = 0;
        for (unsigned i = 0; i < before; i++) identified += teardown && found[i].pid == holder;
        int still = !stat("/old", &prior) && prior.st_dev == state.installed.dev;
        event("busy holders=%u identified=%u still_mounted=%d lazy_detach=0", before, identified, still);
        if (teardown && release_fd >= 0) release_holder("teardown-holder");
        finish("teardown", e, 0);
    }
    require(!stat("/old", &prior) && prior.st_dev == st.st_dev, "root-released");
    /* The ext4 superblock released its exclusive claim: an exclusive reopen succeeds. */
    require(!mknod("/dev/vda-release", S_IFBLK | 0400, state.installed.dev), "release-node");
    int ex = open("/dev/vda-release", O_RDONLY | O_EXCL | O_CLOEXEC);
    int excl = ex < 0 ? errno : 0;
    if (ex >= 0) close(ex);
    event("release ext4_mounts=%u exclusive_reopen_errno=%d", ext4_mounts("/proc/self/mountinfo"), excl);
    require(!excl, "release-claim");
    finish(state.stage[0] ? state.stage : "teardown", state.work_errno, 1);
}

int main(int argc, char **argv)
{
    (void)argc;
    if (getpid() == 1) {
        if (access(STATE, F_OK)) bootstrap();
        if (strcmp(argv[0], ACTOR)) {
            /* SysV re-executed /sbin/init through the bind over the installed path; that
             * mount stays pinned by the executable. Re-exec through the RAM image path. */
            char *const args[] = {ACTOR, NULL};
            execv(WORKER, args);
            require(0, "actor-exec");
        }
        shutdown_vm();
    } else if (strstr(argv[0], "/request")) {
        request_shutdown();
    } else if (strstr(argv[0], "/service")) {
        service();
    }
    require(0, "entry");
    return 125;
}

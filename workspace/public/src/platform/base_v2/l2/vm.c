/* ARM64 QEMU PID 1 only. No service, network or board entry point. */
#define _GNU_SOURCE
#include "mount.inc"
#include <sys/reboot.h>
#include <sys/syscall.h>

#define CONTROL "/sys/module/virtio_blk/parameters/window"
static int disk, block_flush;
static char mode;

static void need(int ok, const char *where)
{
    if (!ok) {
        dprintf(1, "L2 FAIL %s %d\n", where, errno);
        _exit(1);
    }
}

static int command(const char *s)
{
    int fd = open(CONTROL, O_WRONLY);
    if (fd < 0) return -1;
    int ok = write(fd, s, strlen(s)) == (ssize_t)strlen(s);
    return close(fd) || !ok;
}

/* Faults run only after a real ext4 RW mount. M models late attachment
 * failure after the kernel has torn the superblock down. H pins the mount. */
int __real_mount(const char *, const char *, const char *, unsigned long, const void *);
int __wrap_mount(const char *src, const char *dst, const char *type, unsigned long flags, const void *data)
{
    int rc = __real_mount(src, dst, type, flags, data);
    if (rc || strcmp(dst, L2_ROOT) || (flags & MS_RDONLY)) return rc;
    if (mode == 'M') {
        need(!umount(dst), "late mount failure");
        errno = EIO;
        return -1;
    }
    if (mode == 'H') need(open(dst, O_DIRECTORY) >= 0, "held root");
    if (strchr("TCXK", mode)) need(!command((char[]){mode, 0}), "mounted exhaustion");
    return 0;
}

int __real_fsync(int);
int __wrap_fsync(int fd)
{
    struct stat st;
    int rc = __real_fsync(fd);
    if (!rc && !fstat(fd, &st) && S_ISBLK(st.st_mode)) block_flush++;
    return rc;
}

static int select_partition(void) { return command("select"); }

static int window(int stage)
{
    if (stage == L2_RESERVE) return command("reserve");
    int begin = stage == L2_BEGIN;
    int ro = !begin;
    int ok = !command(begin ? "begin" : "end");
    if (begin && !ok) return -1;
    return ioctl(disk, BLKROSET, &ro) || !ok;
}

static void load(const char *name, void *buf, size_t size)
{
    int fd = open(name, O_RDONLY);
    need(fd >= 0 && read(fd, buf, size) == (ssize_t)size && !close(fd), name);
}

int main(void)
{
    static struct l2_plan p;
    char arg[24] = {0}, partname[16] = "/dev/vda41", count[128] = {0};
    struct stat st;
    int ro = 1;
    need(getpid() == 1 && !mount("devtmpfs","/dev","devtmpfs",0,NULL) &&
         !mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL), "RAM");
    int tty = open("/dev/ttyAMA0", O_RDWR);
    need(tty >= 0 && dup2(tty, 1) == 1, "tty");
    load("/mode", &mode, 1);
    if (mode == '0') {
        need(!l2_run(L2_OFF, -1, -1, NULL), "default");
        dprintf(1, "L2 OFF\n");
        reboot(RB_POWER_OFF);
        return 1;
    }
    load("/args", arg, sizeof(arg)-1);
    int mod = open("/disk.ko", O_RDONLY);
    need(mod >= 0 && !syscall(SYS_finit_module, mod, arg, 0) && !close(mod), "driver");
    for (int i=0; i<100 && access(partname, F_OK); i++) usleep(10000);
    disk = open("/dev/vda", O_RDONLY|O_DIRECT);
    need(disk >= 0 && !ioctl(disk, BLKROSET, &ro) && !fstat(disk, &st), "LU0");
    p.lu0 = st.st_rdev;
    if (mode == 'D') strcpy(partname, "/dev/vda40");
    int part = open(partname, O_RDONLY|O_DIRECT);
    need(part >= 0 && !fstat(part, &st), "partition");
    p.part = st.st_rdev;
    load("/pair", p.gpt, sizeof(p.gpt));
    load("/first", p.first, sizeof(p.first));
    load("/uuid", p.uuid, sizeof(p.uuid));
    load("/journal", &p.journal_lba, 8);
    load("/itable", &p.itable, 8);
    load("/inode8", p.inode8, sizeof(p.inode8));
    load("/leaf", p.leaf, sizeof(p.leaf));
    load("/dir", &p.lib_ino, 8);
    load("/nonce", p.nonce, 64);
    p.select_partition = select_partition;
    p.window = mode == 'F' ? NULL : window;
    enum l2_mode action = mode == 'R' ? L2_INSPECT :
                          mode == 'V' || mode == 'B' ? L2_VERIFY : L2_CREATE;
    dprintf(1, "L2 start %c\n", mode);
    int rc = l2_run(action, disk, part, &p);
    int ctl = open(CONTROL, O_RDONLY);
    need(ctl >= 0 && read(ctl, count, sizeof(count)-1) > 0 && !close(ctl), "counts");
    need(!stat(L2_ROOT, &st), "mount status");
    if (strchr("HXK", mode)) {
        dprintf(1, "L2 parked %d %d %s", rc, st.st_dev == p.part, count);
        for (;;) pause(); /* no reset while held or uncertain */
    }
    if (mode == 'M') dprintf(1, "L2 final flush %d\n", block_flush);
    need(st.st_dev != p.part && rc != EBUSY &&
         !ioctl(part, BLKROGET, &ro) && ro && !close(part) && !close(disk), "release");
    dprintf(1, "L2 done %d %s", rc, count);
    reboot(mode == 'B' && !rc ? RB_AUTOBOOT : RB_POWER_OFF);
    return 1;
}

/* SM-G986N offline experiment. No block device writes or directory traversal.
 * The regular-file operation is omitted unless explicitly built for it. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/f2fs.h>
#include <linux/fs.h>
#include <linux/fscrypt.h>
#include <linux/magic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>

#ifdef VM_FIXTURE
#define MEDIA "/dev/outer"
#define LENGTH (320ULL << 20)
#define RESERVE (64ULL << 20)
#else
#define MEDIA "/dev/block/sda37"
#define LENGTH (12ULL << 30)
#define RESERVE (24ULL << 30)
#endif

static void refuse(const char *name, long long measured, long long limit)
{
    fprintf(stderr, "REFUSE check=%s measured=%lld limit=%lld\n", name, measured, limit);
    exit(1);
}

static int checked(int rc, const char *name)
{
    if (rc < 0)
        refuse(name, errno, 0);
    return rc;
}

/* Return 0 for ENODATA, 1 for an installed policy, or negative errno. */
static int policy(int fd)
{
    struct fscrypt_get_policy_ex_arg p = {.policy_size = sizeof(p.policy)};
    int rc = ioctl(fd, FS_IOC_GET_ENCRYPTION_POLICY_EX, &p);
    int err = errno;
    explicit_bzero(&p, sizeof(p));
    return rc == 0 ? 1 : err == ENODATA ? 0 : -err;
}

static int directory(int fd, const char *name)
{
    return checked(openat(fd, name, O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW),
                   fd == AT_FDCWD ? "parent_open_errno" : "directory_open_errno");
}

static unsigned word(const unsigned char *s)
{
    uint32_t x;
    memcpy(&x, s, sizeof(x));
    return le32toh(x);
}

static uint64_t probe(int root)
{
    struct stat m, r;
    unsigned char rec[4096];
    int local = openat(root, "local", O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    int control = local < 0 ? -errno : policy(local);
    printf("policy_data=%d policy_local=%d\n", policy(root), control);
    if (local >= 0)
        close(local);
    int disk = checked(open(MEDIA, O_RDONLY|O_CLOEXEC|O_NOFOLLOW), "media_open_errno");
    checked(fstat(disk, &m), "media_stat_errno");
    checked(fstat(root, &r), "root_stat_errno");
    if (!S_ISBLK(m.st_mode) || m.st_rdev != r.st_dev)
        refuse("data_backing_match", 0, 1);
    uint64_t bytes = 0;
    checked(ioctl(disk, BLKGETSIZE64, &bytes), "size_errno");
    printf("backing_match=1 bytes=%llu\n", (unsigned long long)bytes);
    for (int i = 0; i < 2; i++) {
        ssize_t n = pread(disk, rec, sizeof(rec), i * 4096);
        if (n < 0)
            refuse("sb_read_errno", errno, 0);
        if (n != sizeof(rec))
            refuse("sb_read_bytes", n, sizeof(rec));
        unsigned char *s = rec + 1024;
        if (word(s) != F2FS_SUPER_MAGIC)
            refuse("f2fs_magic", word(s), F2FS_SUPER_MAGIC);
        printf("copy=%d version=%u.%u sector_log=%u block_log=%u segment_log=%u "
               "segments_per_section=%u sections_per_zone=%u feature=%x\n",
               i, word(s+4)&65535, word(s+4)>>16, word(s+8), word(s+16),
               word(s+20), word(s+24), word(s+28), word(s+2180));
        printf("sec_option_field_nonempty=%u known_profile=%u\n",
               !!s[3004], !strncmp((char *)s+3004, "flush_group=5666,inlinecrypt", 64));
        explicit_bzero(rec, sizeof(rec));
    }
    checked(close(disk), "media_close_errno");
    return bytes;
}

#ifdef PREPARE_FILE
static void clear_policy(int fd, const char *label)
{
    int p = policy(fd);
    if (p != 0)
        refuse(label, p, 0);
}

static void prepare(int root, unsigned long long avail)
{
    uint64_t bytes = probe(root);
#ifdef VM_FIXTURE
    const uint64_t capacity = 1ULL << 30;
#else
    const uint64_t capacity = 59443679ULL * 4096;
#endif
    if (bytes != capacity)
        refuse("userdata_bytes", bytes, capacity);
    if (geteuid() != 0)
        refuse("effective_uid", geteuid(), 0);
    clear_policy(root, "parent_policy");
    if (avail < LENGTH + RESERVE)
        refuse("min_available_bytes", avail, LENGTH + RESERVE);
    /* Require a fresh directory. Never open a pre-existing target for writing. */
    checked(mkdirat(root, "y2q_debian", 0700), "new_directory_errno");
    int dir = directory(root, "y2q_debian");
    clear_policy(dir, "directory_policy");
    int fd = checked(openat(dir, "debian.img", O_EXCL|O_CREAT|O_NOFOLLOW|
                            O_RDWR|O_CLOEXEC, 0600), "new_file_errno");
    clear_policy(fd, "file_policy");
    unsigned pin = 1, flags = 0;
    checked(ioctl(fd, F2FS_IOC_SET_PIN_FILE, &pin), "set_pin_errno");
    checked(fallocate(fd, 0, 0, LENGTH), "preallocate_errno");
    static const unsigned char zeros[1 << 20];
    for (off_t i = 0; i < (off_t)LENGTH; i += sizeof(zeros)) {
        ssize_t n = pwrite(fd, zeros, sizeof(zeros), i);
        if (n < 0)
            refuse("zero_fill_errno", errno, 0);
        if (n != sizeof(zeros))
            refuse("zero_fill_bytes", n, sizeof(zeros));
    }
    checked(fsync(fd), "file_sync_errno");
    checked(fsync(dir), "directory_sync_errno");
    checked(fsync(root), "root_sync_errno");
    checked(ioctl(fd, FS_IOC_GETFLAGS, &flags), "flags_errno");
    checked(ioctl(fd, F2FS_IOC_GET_PIN_FILE, &pin), "pin_counter_errno");
    struct stat st;
    checked(fstat(fd, &st), "file_stat_errno");
    if (st.st_size != (off_t)LENGTH)
        refuse("file_bytes", st.st_size, LENGTH);
    if (!(flags & FS_NOCOW_FL))
        refuse("pin_flag", 0, 1);
    clear_policy(fd, "final_policy");
    checked(close(fd), "file_close_errno");
    checked(close(dir), "directory_close_errno");
    printf("CREATED bytes=%llu policy=0 pin=1 gc_count=%u\n", LENGTH, pin);
}
#endif

int main(int argc, char **argv)
{
    setbuf(stdout, NULL);
    umask(077);
    int root = directory(AT_FDCWD, "/data");
    struct statfs fs;
    checked(fstatfs(root, &fs), "statfs_errno");
    if ((uint32_t)fs.f_type != F2FS_SUPER_MAGIC)
        refuse("mount_type", (uint32_t)fs.f_type, F2FS_SUPER_MAGIC);
    unsigned long long avail = (unsigned long long)fs.f_bavail * fs.f_bsize;
    printf("f2fs=1 available_bytes=%llu\n", avail);
    if (argc == 2 && !strcmp(argv[1], "probe"))
        probe(root);
#ifdef PREPARE_FILE
    else if (argc == 2 && !strcmp(argv[1], "create"))
        prepare(root, avail);
#endif
    else
        refuse("recognized_action", 0, 1);
    return checked(close(root), "root_close_errno");
}

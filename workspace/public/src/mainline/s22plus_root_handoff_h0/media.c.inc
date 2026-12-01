/* Executed only after the signed late permit and the original module result.
 * The new node is a single fixed RAM inode. No name scan or writable open. */
#include <linux/fs.h>
#include <sys/sysmacros.h>
#include <sys/statvfs.h>

static int physical_partition(dev_t *result)
{
    char reply[40], canonical[40];
    size_t size;
    unsigned int maj, min;
    int e = read_small("/sys/module/g0q_ml030/parameters/handoff_partition", reply, sizeof(reply)-1, &size);
    if (e) return e;
    reply[size] = 0;
    if (sscanf(reply, "%u:%u", &maj, &min) != 2 || !maj ||
        snprintf(canonical, sizeof(canonical), "%u:%u\n", maj, min) != (int)size ||
        memcmp(canonical, reply, size)) return EPROTO;
    dev_t dev = makedev(maj,min);
    if (major(dev) != maj || minor(dev) != min || now_ms() >= 510000) return ESTALE;
    *result = dev;
    return 0;
}

static int physical_post_media(dev_t root)
{
    dev_t dev;
    int e = physical_partition(&dev);
    return e ? e : (dev == root ? 0 : EXDEV);
}

static int physical_mount_root(void)
{
    if (!handoff_module_ok) return ENODEV;
    dev_t dev;
    int e = physical_partition(&dev);
    if (e) return e;
    if (mknod("/handoff-part", S_IFBLK | 0400, dev)) return errno;
    int fd = open("/handoff-part", O_RDONLY | O_NOFOLLOW | O_DIRECT | O_CLOEXEC);
    if (fd < 0) return errno;
    int ro = 0, logical = 0;
    unsigned long long bytes = 0;
    struct stat st;
    struct statfs fs;
    struct statvfs flags;
    const unsigned long mask = MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC;
    uint8_t digest[32];
    static const uint8_t block[] = {
        0xef,0x8b,0x80,0xbf,0x24,0x5e,0x5e,0x22,0x4b,0x55,0x83,0xe3,0x32,0x6d,0xf7,0x86,
        0x6c,0xb8,0xb1,0x93,0x36,0xe4,0x20,0xd9,0x45,0xab,0x7e,0xa2,0x5e,0x7e,0x34,0x7b
    };
    void *page = NULL;
    if (fstat(fd,&st) || !S_ISBLK(st.st_mode) || st.st_rdev != dev ||
        ioctl(fd,BLKROGET,&ro) || ro != 1 || ioctl(fd,BLKSSZGET,&logical) || logical != 4096 ||
        ioctl(fd,BLKGETSIZE64,&bytes) || bytes != 205576470528ULL ||
        posix_memalign(&page,4096,4096)) e = ESTALE;
    if (!e) {
        if (now_ms() >= 510000 || pread(fd,page,4096,0) != 4096) e = EIO;
        else {
            g_hash(page,4096,digest);
            if (!g_equal(digest,block,32)) e = EBADMSG;
        }
    }
    free(page);
    if (!e) {
        char path[64];
        snprintf(path, sizeof(path), "/proc/self/fd/%d", fd);
        if (now_ms() >= 510000) e = ETIMEDOUT;
        else if (mount(path, "/newroot", "ext4", mask, "noload,nodiscard,errors=remount-ro")) e = errno;
    }
    if (!e && (stat("/newroot",&st) || st.st_dev != dev || statfs("/newroot",&fs) ||
        fs.f_type != EXT4_SUPER_MAGIC || statvfs("/newroot",&flags) || (flags.f_flag & mask) != mask))
        e = EXDEV;
    if (close(fd) && !e) e = errno;
    return e;
}

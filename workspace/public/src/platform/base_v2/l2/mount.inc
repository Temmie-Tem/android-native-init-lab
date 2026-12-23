/* SPDX-License-Identifier: GPL-2.0-only
 * RAM PID 1 only, in a private mount namespace with no other users of the
 * disk. No board binding. The caller supplies immutable private inputs and
 * already-held read-only device fds from the controller, never a by-name path.
 */
#include <endian.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include "../../../native-init/s22plus_native_ext4_core_v1.h"

#define L2_ROOT "/l2"
#define L2_FILE ".s22-l2-nonce"
#define L2_SAFE (MS_NOSUID | MS_NODEV | MS_NOEXEC | MS_NOATIME)
enum l2_mode { L2_OFF, L2_INSPECT, L2_VERIFY, L2_CREATE };
enum l2_stage { L2_END, L2_BEGIN, L2_RESERVE };
struct l2_plan {
    dev_t lu0, part;
    /* P398 primary six + backup nine, both CRCs validated before packaging. */
    uint8_t gpt[FS1_GPT_BYTES], first[FS1_BLOCK], uuid[16], nonce[64];
    uint64_t journal_lba, lib_ino;
    uint64_t itable;
    uint8_t inode8[256], leaf[FS1_BLOCK];
    int (*select_partition)(void); /* end GPT discovery, enable extent reads */
    /* Open once after exclusive release. Close must stop admission, drain,
     * set RO and check completion/error counters even on a failed attempt. */
    int (*window)(int stage);
};

static int l2_device(int fd, dev_t dev, uint64_t bytes, int ro)
{
    struct stat st;
    int logical, readonly;
    uint64_t size;
    return !fstat(fd, &st) && S_ISBLK(st.st_mode) && st.st_rdev == dev &&
           !ioctl(fd, BLKSSZGET, &logical) && logical == FS1_BLOCK &&
           !ioctl(fd, BLKGETSIZE64, &size) && size == bytes &&
           !ioctl(fd, BLKROGET, &readonly) && readonly == ro;
}

static int l2_attr(dev_t part, const char *name, uint64_t expected)
{
    char path[128];
    unsigned long long value;
    snprintf(path, sizeof(path), "/sys/dev/block/%u:%u/%s", major(part), minor(part), name);
    FILE *f = fopen(path, "re");
    if (!f) return 0;
    int ok = fscanf(f, "%llu", &value) == 1 && value == expected;
    return !fclose(f) && ok;
}

static int l2_identity(int disk, int part, const struct l2_plan *p)
{
    static uint8_t table[FS1_GPT_BYTES] __attribute__((aligned(FS1_BLOCK)));
    static const uint16_t name[36] = u"native_data";
    const uint8_t *entry = table + 2*FS1_BLOCK + 40*128;
    char parent[96], whole[96];
    struct stat a, b;
    snprintf(parent, sizeof(parent), "/sys/dev/block/%u:%u/..", major(p->part), minor(p->part));
    snprintf(whole, sizeof(whole), "/sys/dev/block/%u:%u", major(p->lu0), minor(p->lu0));
    return l2_device(disk, p->lu0, FS1_GPT_BLOCKS*FS1_BLOCK, 1) &&
           l2_device(part, p->part, FS1_BYTES, 1) &&
           !stat(parent, &a) && !stat(whole, &b) && a.st_dev == b.st_dev && a.st_ino == b.st_ino &&
           l2_attr(p->part, "partition", 41) && l2_attr(p->part, "start", FS1_FIRST_LBA*8) &&
           l2_attr(p->part, "size", FS1_BLOCKS*8) &&
           pread(disk, table, 6*FS1_BLOCK, 0) == 6*FS1_BLOCK &&
           pread(disk, table+6*FS1_BLOCK, 9*FS1_BLOCK, (FS1_GPT_BLOCKS-9)*FS1_BLOCK) == 9*FS1_BLOCK &&
           fs1_u64(entry+32) == FS1_FIRST_LBA && fs1_u64(entry+40) == FS1_LAST_LBA &&
           !memcmp(entry+56, name, sizeof(name)) &&
           /* Includes both disk GUIDs, both unique partition GUIDs, every
            * other entry, header/array CRCs, PMBR and padding. */
           !memcmp(table, p->gpt, sizeof(table));
}

/* The qualified profile has 256-byte inodes and a group-0 descriptor
 * at block 1. Pin the entire mapping, not just journal logical block 0. */
static int l2_journal(int fd, const struct l2_plan *p, uint8_t *page)
{
    if (pread(fd, page, FS1_BLOCK, FS1_BLOCK) != FS1_BLOCK ||
        !p->itable || p->itable >= FS1_BLOCKS || fs1_u32(page+8) != p->itable ||
        fs1_u32(page+40) || pread(fd, page, FS1_BLOCK, p->itable*FS1_BLOCK) != FS1_BLOCK ||
        memcmp(page+7*256, p->inode8, 256) || fs1_u32(p->inode8+32) != 0x80000)
        return 0;
    const uint8_t *ext = p->inode8+40;
    if (fs1_u16(ext+6)) {
        /* Exactly one index, one external leaf. Reject deeper or split trees. */
        uint64_t leaf = fs1_u32(ext+16);
        if (fs1_u16(ext) != 0xf30a || fs1_u16(ext+6) != 1 || fs1_u16(ext+2) != 1 ||
            fs1_u32(ext+12) || fs1_u16(ext+20) || !leaf || leaf >= FS1_BLOCKS ||
            pread(fd, page, FS1_BLOCK, leaf*FS1_BLOCK) != FS1_BLOCK ||
            memcmp(page, p->leaf, FS1_BLOCK)) return 0;
        ext = page;
    }
    if (fs1_u16(ext) != 0xf30a || fs1_u16(ext+6) || !fs1_u16(ext+2) ||
        fs1_u16(ext+2) > (ext == page ? 340 : 4)) return 0;
    uint64_t blocks = 0;
    for (unsigned i = 0; i < fs1_u16(ext+2); i++) {
        const uint8_t *e = ext+12*(i+1);
        unsigned n = fs1_u16(e+4);
        uint64_t start = fs1_u32(e+8);
        if (fs1_u32(e) != blocks || !n || n > 32768 || fs1_u16(e+6) ||
            !start || start+n > FS1_BLOCKS || (!i && start != p->journal_lba)) return 0;
        blocks += n;
    }
    return !fs1_u32(p->inode8+108) && blocks*FS1_BLOCK == fs1_u32(p->inode8+4) &&
           pread(fd, page, FS1_BLOCK, p->journal_lba*FS1_BLOCK) == FS1_BLOCK &&
           be32toh(fs1_u32(page+16)) == blocks;
}

static int l2_clean(int fd, const struct l2_plan *p, int initial)
{
    uint8_t page[FS1_BLOCK] __attribute__((aligned(FS1_BLOCK)));
    const uint8_t *s = page+1024;
    return pread(fd, page, sizeof(page), 0) == sizeof(page) &&
           fs1_superblock(s, 1024, p->uuid, FS1_BLOCKS) &&
           fs1_u32(s+0x100) == 0xc && !memcmp(s+0x200, (uint8_t[64]){0}, 64) &&
           (!initial || !memcmp(page, p->first, sizeof(page))) &&
           fs1_u32(s+40) >= 8 && l2_journal(fd, p, page) &&
           fs1_u32(page) == htobe32(0xc03b3998) && fs1_u32(page+4) == htobe32(4) &&
           fs1_u32(page+12) == htobe32(FS1_BLOCK) && !fs1_u32(page+28) &&
           !fs1_u32(page+32) && !memcmp(page+48, p->uuid, 16);
}

static int l2_nonce(int dir, const struct l2_plan *p, enum l2_mode mode, int rw)
{
    struct stat st;
    if (mode == L2_INSPECT) return 0;
    if (!rw && mode == L2_CREATE)
        return fstatat(dir, L2_FILE, &st, AT_SYMLINK_NOFOLLOW) < 0 && errno == ENOENT ? 0 : EEXIST;

    int flags = rw ? O_CREAT|O_EXCL|O_WRONLY : O_RDONLY;
    int fd = openat(dir, L2_FILE, flags|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC, 0600);
    if (fd < 0) return errno;
    uint8_t buf[64];
    int rc = EIO;
    if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_dev == p->part &&
        st.st_nlink == 1 && st.st_uid == 0 && (st.st_mode & 07777) == 0600) {
        if (rw) {
            if (write(fd, p->nonce, 64) == 64 && !fsync(fd) && !fsync(dir)) rc = 0;
            else if (errno == ENOSPC) rc = ENOSPC;
        } else if (st.st_size == 64 && read(fd, buf, 64) == 64 && !memcmp(buf, p->nonce, 64))
            rc = 0;
    }
    return close(fd) ? EIO : rc;
}

/* Always return to RAM. A failed ordinary unmount or exclusive reopen
 * prohibits a controlled reset. Never detach, retry the write or repair. */
static int l2_pass(int part, const struct l2_plan *p, enum l2_mode mode, int rw)
{
    char source[64];
    int claim, rc = EIO;
    snprintf(source, sizeof(source), "/proc/self/fd/%d", part);
    if (!l2_device(part, p->part, FS1_BYTES, !rw)) return EIO;
    if (mount(source, L2_ROOT, "ext4", L2_SAFE | (rw ? 0 : MS_RDONLY),
              rw ? "data=ordered,barrier=1,errors=remount-ro,nodiscard,noinit_itable" :
                   "noload,errors=remount-ro,nodiscard,noinit_itable")) goto release;
    int flags = O_DIRECTORY|O_RDONLY|O_NOFOLLOW|O_CLOEXEC;
    int root = open(L2_ROOT, flags);
    struct statvfs v;
    struct stat st;
    if (root >= 0 && !fstat(root, &st) && st.st_dev == p->part &&
        !fstatvfs(root, &v) && (v.f_flag & L2_SAFE) == L2_SAFE && !!(v.f_flag & ST_RDONLY) == !rw) {
        int var = openat(root, "var", flags);
        int dir = var < 0 ? -1 : openat(var, "lib", flags);
        if (dir >= 0 && !fstat(dir, &st) && st.st_dev == p->part &&
            st.st_ino == p->lib_ino && !st.st_uid && !(st.st_mode & 0022))
            rc = rw && p->window(L2_RESERVE) ? EAGAIN : l2_nonce(dir, p, mode, rw);
        if (dir >= 0 && close(dir)) rc = EIO;
        if (var >= 0 && close(var)) rc = EIO;
    }
    if (root >= 0 && rw && syncfs(root)) rc = EIO;
    if (root >= 0 && close(root)) rc = EIO;
    if (umount(L2_ROOT)) return EBUSY;
release: /* Even failed attachment can have dirtied the superblock. */
    claim = open(source, O_RDONLY|O_CLOEXEC|O_EXCL);
    if (claim < 0) return EBUSY;
    if (rw && fsync(claim)) rc = EIO; /* final block-device flush */
    if (close(claim)) rc = EIO;
    return rc;
}

static int l2_run(enum l2_mode mode, int disk, int part, const struct l2_plan *p)
{
    if (mode == L2_OFF) return 0;
    if (mode < L2_INSPECT || mode > L2_CREATE || !p || !l2_identity(disk, part, p))
        return ESTALE;
    if (!p->select_partition || p->select_partition()) return EPERM;
    if (!l2_clean(part, p, 1)) return EUCLEAN;
    int rc = l2_pass(part, p, mode, 0);
    if (rc) return rc;
    if (!l2_device(part, p->part, FS1_BYTES, 1) || !l2_clean(part, p, 1)) return EUCLEAN;
    if (mode != L2_CREATE) return 0;
    if (!p->window) return EROFS; /* only the verified RO inspection ran */
    rc = p->window(L2_BEGIN) ? EPERM : l2_pass(part, p, mode, 1);
    int close_error = p->window(L2_END);
    if (rc == EBUSY) return EBUSY; /* never clear an outstanding mount/claim */
    if (close_error || !l2_device(part, p->part, FS1_BYTES, 1) || !l2_clean(part, p, 0))
        return EUCLEAN;
    return rc;
}

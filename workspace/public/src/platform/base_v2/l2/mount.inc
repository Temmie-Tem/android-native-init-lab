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
struct l2_plan {
    dev_t lu0, part;
    /* P398 primary six + backup nine, both CRCs validated before packaging. */
    uint8_t gpt[FS1_GPT_BYTES], first[FS1_BLOCK], uuid[16], nonce[64];
    uint64_t journal_lba, lib_ino;
    int (*select_partition)(void); /* end GPT discovery, enable extent reads */
    /* Open once after exclusive release. Close must stop admission, drain,
     * set RO and check completion/error counters even on a failed attempt. */
    int (*window)(int open);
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

static int l2_clean(int fd, const struct l2_plan *p, int initial)
{
    uint8_t page[FS1_BLOCK] __attribute__((aligned(FS1_BLOCK)));
    const uint8_t *s = page+1024;
    /* The journal's physical block is independently pinned from inode 8. */
    return pread(fd, page, sizeof(page), 0) == sizeof(page) &&
           fs1_superblock(s, 1024, p->uuid, FS1_BLOCKS) &&
           fs1_u32(s+0x100) == 0xc && !memcmp(s+0x200, (uint8_t[64]){0}, 64) &&
           (!initial || !memcmp(page, p->first, sizeof(page))) &&
           p->journal_lba && p->journal_lba < FS1_BLOCKS &&
           pread(fd, page, sizeof(page), p->journal_lba*FS1_BLOCK) == sizeof(page) &&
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
    int rc = EIO;
    snprintf(source, sizeof(source), "/proc/self/fd/%d", part);
    if (!l2_device(part, p->part, FS1_BYTES, !rw) ||
        mount(source, L2_ROOT, "ext4", L2_SAFE | (rw ? 0 : MS_RDONLY),
              rw ? "data=ordered,barrier=1,errors=remount-ro,nodiscard,noinit_itable" :
                   "noload,errors=remount-ro,nodiscard,noinit_itable")) return EIO;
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
            rc = l2_nonce(dir, p, mode, rw);
        if (dir >= 0 && close(dir)) rc = EIO;
        if (var >= 0 && close(var)) rc = EIO;
    }
    if (root >= 0 && rw && syncfs(root)) rc = EIO;
    if (root >= 0 && close(root)) rc = EIO;
    if (umount(L2_ROOT)) return EBUSY;
    int claim = open(source, O_RDONLY|O_CLOEXEC|O_EXCL);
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
    rc = p->window(1) ? EPERM : l2_pass(part, p, mode, 1);
    if (p->window(0) || !l2_device(part, p->part, FS1_BYTES, 1) || !l2_clean(part, p, 0))
        return EUCLEAN;
    return rc;
}

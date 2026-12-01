/* Host qualification component for the read-only installed-root pilot.
 * Call only on a separately identified, read-only/noexec installed filesystem.
 * Opens canonical package files without following any symlink. The original
 * mount remains noexec. This is not a root admission or a boot entry.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/mount.h>
#include <linux/openat2.h>
#include <linux/magic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <sys/xattr.h>
#include <unistd.h>
#include "../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"

struct member {
    const char *path;
    unsigned mode;
    unsigned size;
    const char *sha256;
};
#include "installed-elf-seal.h"

static int open_member(int root, const char *name)
{
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK,
        .resolve = RESOLVE_BENEATH | RESOLVE_NO_MAGICLINKS | RESOLVE_NO_SYMLINKS
    };
    return syscall(SYS_openat2, root, name, &how, sizeof(how));
}

static int match_file(int fd, const struct member *m, dev_t dev)
{
    struct stat st;
    unsigned char data[8192], digest[32];
    struct s22plus_max77705_runtime_sha256 h;
    if (fstat(fd, &st) || st.st_dev != dev || st.st_mode != m->mode ||
        !S_ISREG(st.st_mode) || st.st_uid || st.st_gid || st.st_nlink != 1 ||
        st.st_size != m->size || (st.st_mode & 06022)) return -1;
    if (fgetxattr(fd, "security.capability", NULL, 0) != -1 ||
        (errno != ENODATA && errno != EOPNOTSUPP)) return -1;
    s22plus_max77705_runtime_sha256_init(&h);
    size_t done = 0;
    while (done < m->size) {
        ssize_t n = read(fd, data, sizeof(data));
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0 || (size_t)n > m->size - done) return -1;
        s22plus_max77705_runtime_sha256_update(&h, data, n);
        done += n;
    }
    if (read(fd, data, 1) != 0) return -1;
    s22plus_max77705_runtime_sha256_final(&h, digest);
    char hex[65];
    for (unsigned i = 0; i < sizeof(digest); i++)
        snprintf(hex + 2*i, 3, "%02x", digest[i]);
    return strcmp(hex, m->sha256) ? -1 : 0;
}

static int mount_flags(int fd, int executable)
{
    struct statvfs st;
    if (fstatvfs(fd, &st)) return -1;
    const unsigned long fixed = ST_RDONLY | ST_NOSUID | ST_NODEV;
    return (st.f_flag & fixed) == fixed && !!(st.f_flag & ST_NOEXEC) == !executable ? 0 : -1;
}

static int expose(int root, int fd, const char *name)
{
    struct mount_attr flags = {
        .attr_set = MOUNT_ATTR_RDONLY | MOUNT_ATTR_NOSUID | MOUNT_ATTR_NODEV,
        .attr_clr = MOUNT_ATTR_NOEXEC
    };
    struct stat before, after;
    if (fstat(fd, &before)) return -1;
    int tree = syscall(SYS_open_tree, fd, "", AT_EMPTY_PATH | OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC);
    if (tree < 0) return -1;
    int rc = syscall(SYS_mount_setattr, tree, "", AT_EMPTY_PATH, &flags, sizeof(flags));
    if (!rc) rc = syscall(SYS_move_mount, tree, "", fd, "", MOVE_MOUNT_F_EMPTY_PATH | MOVE_MOUNT_T_EMPTY_PATH);
    if (close(tree) || rc) return -1;
    int fresh = open_member(root, name);
    if (fresh < 0) return -1;
    rc = fstat(fresh, &after) || after.st_dev != before.st_dev || after.st_ino != before.st_ino ||
         mount_flags(fresh, 1);
    return close(fresh) || rc ? -1 : 0;
}

int main(void)
{
    struct stat st;
    struct statfs fs;
    int root = open("/newroot", O_DIRECTORY | O_NOFOLLOW | O_RDONLY | O_CLOEXEC);
    if (root < 0 || fstat(root, &st) || fstatfs(root, &fs) || fs.f_type != EXT4_SUPER_MAGIC ||
        mount_flags(root, 0)) return 1;
    enum { count = sizeof(members)/sizeof(members[0]) };
    int files[count];
    unsigned held = 0;
    int rc = 1;
    for (unsigned i = 0; i < count; i++) {
        files[i] = open_member(root, members[i].path);
        if (files[i] < 0) goto out;
        held++;
        if (mount_flags(files[i], 0) || match_file(files[i], &members[i], st.st_dev)) goto out;
    }
    for (unsigned i = 0; i < count; i++)
        if (expose(root, files[i], members[i].path)) goto out;
    rc = mount_flags(root, 0) ? 1 : 0;
out:
    while (held)
        if (close(files[--held])) rc = 1;
    if (close(root)) rc = 1;
    return rc;
}

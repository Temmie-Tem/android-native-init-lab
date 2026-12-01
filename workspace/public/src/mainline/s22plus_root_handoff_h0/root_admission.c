/* H0 mounted-view qualification. This program only reads a separately bound
 * read-only, noexec ext4 tree. It cannot authorize, mount or execute it. */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <linux/openat2.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include "../../native-init/s22plus_fyg8_max77705_result_parser.inc.c"

struct expected {
    const char *name, *link, *hash;
    unsigned mode, uid, gid, min_size, max_size, children, links, accounting, boot_count;
};
#include "installed-tree.h"

/* Leave time inside the physical 525-second pre-return ceiling. */
static uint64_t until;
static uint64_t boot_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_BOOTTIME, &ts)) return UINT64_MAX;
    return 1000 * (uint64_t)ts.tv_sec + ts.tv_nsec / 1000000;
}
static int open_entry(int root, const char *name, int flags)
{
    struct open_how how = {
        .flags = flags | O_CLOEXEC | O_NOFOLLOW | ((flags & O_PATH) ? 0 : O_NONBLOCK),
        .resolve = RESOLVE_NO_XDEV | RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS | RESOLVE_NO_MAGICLINKS
    };
    return syscall(SYS_openat2, root, name, &how, sizeof(how));
}

/* Exact per-directory counts together with positive lookup of every expected
 * child rule out extra children, even in formerly unlisted subdirectories. */
static int count_names(int fd, unsigned expected)
{
    int copy = fcntl(fd, F_DUPFD_CLOEXEC, 3);
    if (copy < 0) return -1;
    DIR *dp = fdopendir(copy);
    if (!dp) { close(copy); return -1; }
    int rc = -1;
    unsigned names = 0;
    for (;;) {
        if (boot_ms() >= until) break;
        errno = 0;
        struct dirent *de = readdir(dp);
        if (!de) {
            rc = errno == 0 && names == expected ? 0 : -1;
            break;
        }
        if (!strcmp(de->d_name, ".") || !strcmp(de->d_name, "..")) continue;
        if (++names > expected) break;
    }
    if (closedir(dp)) rc = -1;
    return rc;
}

static int fixed_contents(int fd, const struct expected *e, unsigned size)
{
    struct s22plus_max77705_runtime_sha256 ctx;
    unsigned char buf[32768], raw[32];
    s22plus_max77705_runtime_sha256_init(&ctx);
    unsigned done = 0;
    while (done < size) {
        if (boot_ms() >= until) return -1;
        ssize_t n = read(fd, buf, sizeof(buf));
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0 || (size_t)n > size - done) return -1;
        done += n;
        s22plus_max77705_runtime_sha256_update(&ctx, buf, n);
    }
    if (boot_ms() >= until || read(fd, buf, 1) != 0) return -1;
    s22plus_max77705_runtime_sha256_final(&ctx, raw);
    char hex[65];
    for (unsigned i = 0; i < sizeof(raw); i++) snprintf(hex+2*i, 3, "%02x", raw[i]);
    return strcmp(hex,e->hash) ? -1 : 0;
}

/* SysV boot history retains one decimal boot counter and a terminal newline. */
static int check_counter(int fd, unsigned size)
{
    char value[6];
    if (size < 2 || size > sizeof(value) || read(fd, value, sizeof(value)) != (ssize_t)size ||
        value[size - 1] != '\n' || value[0] == '0') return -1;
    unsigned count = 0;
    for (unsigned i = 0; i < size - 1; i++) {
        if (value[i] < '0' || value[i] > '9') return -1;
        count = 10 * count + (unsigned)(value[i] - '0');
    }
    return count && count <= 99998 ? 0 : -1;
}

static int inspect(int root, dev_t dev, const struct expected *e)
{
    /* Check type using an O_PATH fd before opening an ordinary file. */
    int fd = open_entry(root, e->name, O_PATH);
    if (fd < 0) return -1;
    struct stat st, actual;
    int rc = -1;
    if (fstat(fd,&st) || st.st_dev != dev || st.st_mode != e->mode ||
        st.st_uid != e->uid || st.st_gid != e->gid || (e->links && st.st_nlink != e->links) ||
        (e->accounting && st.st_size % 400 != 0)) goto out;
    if (S_ISLNK(st.st_mode)) {
        char dest[4096];
        ssize_t n = readlinkat(fd,"",dest,sizeof(dest));
        rc = n >= 0 && (size_t)n == strlen(e->link) && !memcmp(dest,e->link,n) ? 0 : -1;
        goto out;
    }
    if (boot_ms() >= until || (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode))) goto out;
    int contents = open_entry(root,e->name,O_RDONLY | (S_ISDIR(st.st_mode) ? O_DIRECTORY : 0));
    if (contents < 0) goto out;
    if (!fstat(contents,&actual) && actual.st_dev == dev && actual.st_ino == st.st_ino &&
        actual.st_mode == st.st_mode) {
        if (S_ISDIR(actual.st_mode))
            rc = count_names(contents,e->children);
        else if (actual.st_size >= e->min_size && actual.st_size <= e->max_size)
            {
            if (e->boot_count) rc = check_counter(contents, (unsigned)actual.st_size);
            else if (e->hash[0]) rc = fixed_contents(contents, e, (unsigned)actual.st_size);
            else rc = 0;
        }
    }
    if (close(contents)) rc = -1;
out:
    return close(fd) ? -1 : rc;
}

int main(void)
{
    uint64_t start = boot_ms();
    if (start >= 510000) return 1;
    until = start + 120000 < 510000 ? start + 120000 : 510000;
    int root = open("/newroot",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    struct statfs fs;
    struct statvfs flags;
    unsigned long required = ST_RDONLY | ST_NOEXEC | ST_NODEV | ST_NOSUID;
    if (root < 0 || fstat(root,&st) || fstatfs(root,&fs) || fs.f_type != EXT4_SUPER_MAGIC ||
        fstatvfs(root,&flags) || (flags.f_flag & required) != required || count_names(root,root_children)) {
        fputs("G0Q_ROOT_REFUSED top\n",stderr);
        return 1;
    }
    for (unsigned i=0;i<sizeof(tree)/sizeof(tree[0]);i++) {
        if (boot_ms() >= until || inspect(root,st.st_dev,&tree[i])) {
            fprintf(stderr,"G0Q_ROOT_REFUSED row=%u elapsed_ms=%llu expired=%d\n", i+1,
                    (unsigned long long)(boot_ms()-start), boot_ms() >= until);
            close(root);
            return 1;
        }
    }
    if (boot_ms() >= until || close(root)) return 1;
    printf("G0Q_ROOT_CHECKED rows=%zu\n",sizeof(tree)/sizeof(tree[0]));
    return 0;
}

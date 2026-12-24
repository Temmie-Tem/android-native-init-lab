// SPDX-License-Identifier: GPL-2.0-only
/* IYC2 partition observation only. Run in an isolated RAM guest with trusted
 * sysfs/devtmpfs and an already read-only controller. Never grants a handle. */
#define _GNU_SOURCE
#include <dirent.h>
#include <endian.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <linux/fs.h>
#include <linux/if_alg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

typedef uint64_t u64;
typedef unsigned char byte;
enum { B = 4096, FIRST = 3015168, END = 62458847, N = 62458880, SLOT = 37 };
static const u64 blocks[] = { N, 2048, 2048, 15360 };

static void check(const char *name, u64 value, u64 limit)
{
    if (value != limit) {
        printf("REFUSE check=%s measured=%" PRIu64 " limit=%" PRIu64 "\n",
               name, value, limit);
        exit(1);
    }
}

static void system_error(const char *name)
{
    check(name, errno ? errno : EIO, 0);
}

static u64 number(int dir, const char *file)
{
    int fd = openat(dir, file, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) system_error(file);
    char buf[40] = {0};
    ssize_t n = read(fd, buf, sizeof(buf)-1);
    if (n < 0) system_error(file);
    close(fd);
    char *end;
    errno = 0;
    u64 v = strtoull(buf, &end, 10);
    check(file, !errno && end != buf && *end == '\n' && end+1 == buf+n, 1);
    return v;
}

struct node { int fd, sys; };

static struct node hold(const char *name)
{
    char path[PATH_MAX];
    struct stat st;
    snprintf(path, sizeof(path), "/dev/%s", name);
    if (lstat(path, &st)) system_error("node_stat");
    check("block_node", S_ISBLK(st.st_mode), 1);
    dev_t dev = st.st_rdev;
    int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_DIRECT | O_NOFOLLOW);
    if (fd < 0 || fstat(fd, &st)) system_error("block_open");
    check("node_stable", S_ISBLK(st.st_mode) && dev == st.st_rdev, 1);
    snprintf(path, sizeof(path), "/sys/dev/block/%u:%u", major(dev), minor(dev));
    int sys = open(path, O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (sys < 0) system_error("sysfs_block");
    char other[PATH_MAX];
    snprintf(other, sizeof(other), "/sys/class/block/%s", name);
    struct stat ref;
    if (fstat(sys, &st) || stat(other, &ref)) system_error("sysfs_stat");
    check("class_matches_fd", st.st_dev == ref.st_dev && st.st_ino == ref.st_ino, 1);
    return (struct node){fd, sys};
}

static void geometry(struct node n, u64 count)
{
    int ro, logical;
    u64 size;
    if (ioctl(n.fd, BLKROGET, &ro)) system_error("ro_ioctl");
    check("read_only", ro, 1);
    if (ioctl(n.fd, BLKSSZGET, &logical)) system_error("logical_ioctl");
    check("logical_bytes", logical, B);
    if (ioctl(n.fd, BLKGETSIZE64, &size)) system_error("capacity_ioctl");
    check("capacity_bytes", size, count*B);
    check("sysfs_sectors", number(n.sys, "size"), count*(B/512));
}

/* The observed sd host has one target, four LUs and no other sd disk.
 * Enumeration order and assigned host number are immaterial. */
static struct node find_parent(void)
{
    struct node parent = {0};
    DIR *dir = opendir("/sys/block");
    if (!dir) system_error("inventory_open");
    unsigned seen = 0, host = 0, channel = 0, target = 0;
    for (;;) {
        errno = 0;
        struct dirent *e = readdir(dir);
        if (!e) {
            if (errno) system_error("inventory_read");
            break;
        }
        if (strncmp(e->d_name, "sd", 2)) continue;
        struct node disk = hold(e->d_name);
        char link[PATH_MAX];
        ssize_t len = readlinkat(disk.sys, "device", link, sizeof(link)-1);
        if (len < 0) system_error("scsi_link");
        link[len] = 0;
        const char *p = strrchr(link, '/');
        unsigned h, c, t;
        u64 lu;
        char extra;
        check("scsi_tuple", p && sscanf(p+1, "%u:%u:%u:%" SCNu64 "%c",
              &h, &c, &t, &lu, &extra) == 4, 1);
        if (!seen) { host = h; channel = c; target = t; }
        check("single_target", host == h && channel == c && target == t, 1);
        if (lu >= 4) check("max_lu", lu, 3);
        check("duplicate_lu", !!(seen & (1u << lu)), 0);
        seen |= 1u << lu;
        geometry(disk, blocks[lu]);
        if (!lu) parent = disk;
        else { close(disk.fd); close(disk.sys); }
    }
    closedir(dir);
    check("lu_mask", seen, 15);
    return parent;
}

static void verify_child(struct node disk, struct node part)
{
    struct stat a, b;
    if (fstat(disk.sys, &a) || fstatat(part.sys, "..", &b, 0))
        system_error("parent_stat");
    check("parent_is_lu0", a.st_dev == b.st_dev && a.st_ino == b.st_ino, 1);
    check("slot", number(part.sys, "partition"), SLOT);
    check("start512", number(part.sys, "start"), (u64)FIRST*(B/512));
    geometry(part, END-FIRST);
}

static void fetch(int fd, u64 lba, unsigned count, byte *buf)
{
    ssize_t n = pread(fd, buf, count*B, lba*B);
    if (n < 0) system_error("read_errno");
    check("read_bytes", n, count*B);
}

static uint32_t get32(const byte *p)
{
    uint32_t x;
    memcpy(&x, p, sizeof(x));
    return le32toh(x);
}

static u64 get64(const byte *p)
{
    return get32(p) | ((u64)get32(p+4) << 32);
}

static uint32_t crc32(const byte *p, unsigned n)
{
    uint32_t crc = UINT32_MAX;
    while (n--) {
        crc ^= *p++;
        for (int i=0; i<8; i++) crc = (crc >> 1) ^ ((crc & 1) ? 0xedb88320U : 0);
    }
    return ~crc;
}

static void header(const byte *h, const byte *table, int primary)
{
    byte copy[92];
    check("gpt_magic", !memcmp(h, "EFI PART", 8), 1);
    check("header_bytes", get32(h+12), sizeof(copy));
    memcpy(copy, h, sizeof(copy));
    memset(copy+16, 0, 4);
    check(primary ? "primary_crc" : "backup_crc", crc32(copy, sizeof(copy)), get32(h+16));
    check("self_lba", get64(h+24), primary ? 1 : N-1);
    check("peer_lba", get64(h+32), primary ? N-1 : 1);
    check("first_usable", get64(h+40), 6);
    check("last_usable", get64(h+48), END-1);
    check("array_lba", get64(h+72), primary ? 2 : END);
    check("slots", get32(h+80), 44);
    check("entry_bytes", get32(h+84), 128);
    check(primary ? "primary_array_crc" : "backup_array_crc", crc32(table, 44*128), get32(h+88));
}

static void sealed(const byte *data, size_t len)
{
    /* SHA-256 of the seven captured full blocks in ascending LBA order.
     * Includes type, unique IDs, PMBR and padding. No user-selected profile. */
    static const char pin[] = "b98b47c0d13998e7b36f50fe2ec4377b64f47529459b6b80b962270a3ed3c681";
    struct sockaddr_alg alg = {.salg_family=AF_ALG, .salg_type="hash", .salg_name="sha256"};
    int s = socket(AF_ALG, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (s < 0 || bind(s, (void *)&alg, sizeof(alg))) system_error("hash_setup");
    int op = accept(s, NULL, NULL);
    if (op < 0) system_error("hash_open");
    ssize_t n = send(op, data, len, MSG_NOSIGNAL);
    if (n < 0) system_error("hash_send");
    check("hash_input", n, len);
    byte digest[32];
    n = read(op, digest, sizeof(digest));
    if (n < 0) system_error("hash_read");
    check("hash_output", n, sizeof(digest));
    close(op);
    close(s);
    char hex[65];
    for (int i=0; i<32; i++) snprintf(hex+2*i, 3, "%02x", digest[i]);
    check("captured_gpt", !strcmp(pin, hex), 1);
}

static void tables(int fd)
{
    static byte raw[7*B] __attribute__((aligned(B)));
    fetch(fd, 0, 4, raw);
    fetch(fd, END, 2, raw+4*B);
    fetch(fd, N-1, 1, raw+6*B);
    const byte *a = raw+2*B, *b = raw+4*B;
    header(raw+B, a, 1);
    header(raw+6*B, b, 0);
    check("arrays_equal", !memcmp(a, b, 44*128), 1);
    const byte *row = a + (SLOT-1)*128;
    check("first_lba", get64(row+32), FIRST);
    check("last_lba", get64(row+40), END-1);
    check("attributes", get64(row+48), 59443200);
    static const byte label[72] = {'u',0,'s',0,'e',0,'r',0,'d',0,'a',0,'t',0,'a'};
    check("gpt_label", !memcmp(row+56, label, sizeof(label)), 1);
    sealed(raw, sizeof(raw));
}

static void probe(int disk, int part)
{
    static byte a[2*B] __attribute__((aligned(B))), b[2*B] __attribute__((aligned(B)));
    fetch(disk, FIRST, 2, a);
    fetch(part, 0, 2, b);
    check("views_equal", !memcmp(a, b, sizeof(a)), 1);
    for (int i=0; i<2; i++) {
        const byte *p = a+i*B+1024;
        check(i ? "second_magic" : "first_magic", get32(p) == 0xf2f52010U, 1);
        check("block_log", get32(p+16), 12);
        check("segment_log", get32(p+20), 9);
        check("section_segments", get32(p+24), 1);
        check("volume_blocks", get64(p+36), 59443675);
        check("main_first", get32(p+92), 179200);
        check("features", get32(p+2180), 1153);
    }
}

int main(int argc, char **argv)
{
    check("arguments", argc-1, 1);
    check("candidate_syntax", !strncmp(argv[1], "sd", 2) && strlen(argv[1]) < 32 &&
          strspn(argv[1], "abcdefghijklmnopqrstuvwxyz0123456789") == strlen(argv[1]), 1);
    struct node disk = find_parent(), part = hold(argv[1]);
    u64 seq = number(disk.sys, "diskseq");
    verify_child(disk, part);
    tables(disk.fd);
    probe(disk.fd, part.fd);
    geometry(disk, N);
    verify_child(disk, part);
    check("same_diskseq", number(disk.sys, "diskseq") == seq, 1);
    printf("MATCH_RO lu=0 slot=%d first=%d end=%d\n", SLOT, FIRST, END);
    return 0;
}

/* H0 allocated-block reader. The launcher supplies the admitted, read-only
 * source descriptor. This core has no path, mount, target or USB interface. */
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <time.h>
#include <ext2fs/ext2fs.h>

#define BLOCK_BYTES 4096U
#define BLOCKS 50189568U
#define MAX_BLOCKS ((8ULL << 30) / BLOCK_BYTES)
#define MAX_RUNS 65536U
#define MIB (1U << 20)

struct extent { uint32_t first, count; };
static struct extent runs[MAX_RUNS];
static _Alignas(BLOCK_BYTES) unsigned char buffer[64 * 1024];
static _Alignas(BLOCK_BYTES) unsigned char meta_page[BLOCK_BYTES];

static int reject(const char *reason)
{
    fprintf(stderr, "backup check failed: %s\n", reason);
    return -1;
}

static uint64_t end_ms;

static int expired(void)
{
    struct timespec t;
    if (!end_ms) return 0;
    return clock_gettime(CLOCK_BOOTTIME,&t) ||
           (uint64_t)t.tv_sec*1000 + (uint64_t)t.tv_nsec/1000000 >= end_ms;
}
static ssize_t read_before_end(int fd, void *p, size_t len, off_t pos)
{
    if (expired()) { errno=ETIMEDOUT; return -1; }
    return pread(fd,p,len,pos);
}

static int emit(const void *buf, size_t bytes)
{
    const uint8_t *p = buf;
    while (bytes) {
        if (expired()) return reject("data deadline");
        ssize_t n = write(STDOUT_FILENO, p, bytes);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return reject("stream write");
        p += n;
        bytes -= n;
    }
    return 0;
}

/* Single-threaded, per-pass metadata admission. No file open, writes or
 * speculative reads. Count the separately read primary superblock as well. */
static struct {
    int fd;
    uint64_t bytes;
    blk64_t bitmap[1532];
    unsigned bitmaps;
    struct struct_io_channel channel;
} metadata;

static struct struct_io_manager metadata_manager;

static errcode_t meta_open(const char *name, int flags, io_channel *out)
{
    if (flags || strcmp(name, "admitted")) return EACCES;
    metadata.channel = (struct struct_io_channel){
        .magic=EXT2_ET_MAGIC_IO_CHANNEL, .manager=&metadata_manager,
        .block_size=1024, .refcount=1
    };
    *out = &metadata.channel;
    return 0;
}

static errcode_t meta_close(io_channel ch)
{
    ch->magic = 0;
    return 0;
}

static errcode_t meta_size(io_channel ch, int size)
{
    if (size != 1024 && size != BLOCK_BYTES) return EINVAL;
    ch->block_size = size;
    return 0;
}

static errcode_t meta_read64(io_channel ch, unsigned long long block, int count, void *buf)
{
    if (block >= (uint64_t)BLOCKS * BLOCK_BYTES / ch->block_size || count == 0) return EINVAL;
    uint64_t off = block * ch->block_size;
    uint64_t len = count < 0 ? (uint64_t)(-(int64_t)count) : (uint64_t)count * ch->block_size;
    int super = off == 1024 && len == 1024;
    uint64_t charged = super ? BLOCK_BYTES : len;
    if (charged > 32U * MIB - metadata.bytes) return EFBIG;
    int allowed = (off == 1024 && len == 1024) ||
                  (off >= BLOCK_BYTES && off + len <= 25U * BLOCK_BYTES);
    if (!allowed && len == BLOCK_BYTES && ch->block_size == BLOCK_BYTES) {
        for (unsigned i = 0; i < metadata.bitmaps; ++i)
            if (block == metadata.bitmap[i]) { allowed = 1; break; }
    }
    if (!allowed) return EACCES;
    if (!super && (off % BLOCK_BYTES || len % BLOCK_BYTES)) return EINVAL;
    metadata.bytes += charged;
    if (super) {
        if (read_before_end(metadata.fd, meta_page, BLOCK_BYTES, 0) != BLOCK_BYTES) return EIO;
        memcpy(buf, meta_page + 1024, len);
    } else {
        for (size_t i = 0; i < len; i += BLOCK_BYTES) {
            if (read_before_end(metadata.fd, meta_page, BLOCK_BYTES, off+i) != BLOCK_BYTES) return EIO;
            memcpy((char *)buf+i, meta_page, BLOCK_BYTES);
        }
    }
    return 0;
}

static errcode_t meta_read(io_channel ch, unsigned long block, int count, void *buf)
{
    return meta_read64(ch, block, count, buf);
}

static struct struct_io_manager metadata_manager = {
    .magic=EXT2_ET_MAGIC_IO_MANAGER, .name="fixed ext4 metadata",
    .open=meta_open, .close=meta_close, .set_blksize=meta_size,
    .read_blk=meta_read, .read_blk64=meta_read64
};

/* The retained FYG8 ext4 format is little endian on both test platforms. */
static int layout(int fd, const uint8_t uuid[16], uint32_t *count)
{
    struct ext2_super_block sb;
    if (read_before_end(fd, meta_page, BLOCK_BYTES, 0) != BLOCK_BYTES) return reject("superblock read");
    memcpy(&sb, meta_page + 1024, sizeof(sb));
    if (sb.s_magic != EXT2_SUPER_MAGIC || sb.s_state != EXT2_VALID_FS ||
        sb.s_last_orphan || sb.s_error_count || memcmp(sb.s_uuid, uuid, 16) ||
        sb.s_blocks_count != BLOCKS || sb.s_blocks_count_hi || sb.s_first_data_block ||
        sb.s_log_block_size != 2 || sb.s_log_cluster_size != 2 ||
        sb.s_blocks_per_group != 32768 || sb.s_clusters_per_group != 32768 ||
        sb.s_desc_size != 64 || sb.s_inode_size != 256 || sb.s_inodes_per_group != 2048 ||
        sb.s_feature_compat != 0x2c || sb.s_feature_incompat != 0x2c2 ||
        sb.s_feature_ro_compat != 0x46b || sb.s_journal_inum != 8 || sb.s_journal_dev ||
        sb.s_checksum_type != EXT2_CRC32C_CHKSUM ||
        ext2fs_crc32c_le(~0U, (const unsigned char *)&sb, offsetof(struct ext2_super_block, s_checksum)) != sb.s_checksum)
        return reject("clean sealed ext4 identity, features or checksum");

    metadata.fd = fd;
    metadata.bytes = BLOCK_BYTES;
    metadata.bitmaps = 0;
    ext2_filsys fs = NULL;
    if (ext2fs_open("admitted", EXT2_FLAG_64BITS, 0, 0, &metadata_manager, &fs))
        return reject("group descriptor read");
    int ret = -1;
    if (fs->group_desc_count != 1532 || ext2fs_check_desc(fs)) goto done;
    for (dgrp_t g = 0; g < fs->group_desc_count; ++g) {
        if (!ext2fs_group_desc_csum_verify(fs, g)) goto done;
        blk64_t bitmap = ext2fs_block_bitmap_loc(fs, g);
        if (bitmap == 0 || bitmap >= BLOCKS) goto done;
        metadata.bitmap[metadata.bitmaps++] = bitmap;
    }
    if (ext2fs_read_block_bitmap(fs)) goto done;
    uint32_t used = 0, nr = 0;
    for (dgrp_t g = 0; g < fs->group_desc_count; ++g) {
        uint32_t free_count = 0;
        uint32_t group_start_run = nr;
        blk64_t last = ext2fs_group_last_block2(fs, g);
        for (blk64_t b = ext2fs_group_first_block2(fs, g); b <= last; ++b) {
            if (!ext2fs_test_block_bitmap2(fs->block_map, b)) { ++free_count; continue; }
            if (++used > MAX_BLOCKS) goto done;
            if (nr > group_start_run && runs[nr-1].first + runs[nr-1].count == b) ++runs[nr-1].count;
            else {
                if (nr == MAX_RUNS || b >= BLOCKS) goto done;
                runs[nr++] = (struct extent){b, 1};
            }
        }
        if (free_count != ext2fs_bg_free_blocks_count(fs, g)) goto done;
    }
    if (!nr || used != BLOCKS - ext2fs_free_blocks_count(fs->super)) goto done;
    *count = nr;
    ret = 0;
done:
    ext2fs_free(fs);
    return ret ? reject("allocation metadata, checksum, counts or budget") : 0;
}

int backup_pass_budget(int fd, const unsigned char uuid[16], unsigned pass, uint64_t limit, uint64_t rate)
{
    end_ms = limit;
    uint32_t nr = 0;
    if ((fcntl(fd, F_GETFL) & O_ACCMODE) != O_RDONLY || (pass != 1 && pass != 2))
        return reject("read-only fd and pass");
    if (layout(fd, uuid, &nr)) return -1;
    if (limit) {
        uint64_t blocks=0;
        for(uint32_t i=0;i<nr;i++) blocks+=runs[i].count;
        struct timespec t;
        if (!rate || clock_gettime(CLOCK_BOOTTIME,&t)) return reject("calibration missing");
        uint64_t now=(uint64_t)t.tv_sec*1000+(uint64_t)t.tv_nsec/1000000;
        uint64_t bytes=blocks*BLOCK_BYTES*(3-pass);
        if (now+30000>=limit || (bytes*1000+rate-1)/rate>limit-now-30000)
            return reject("calibrated throughput leaves insufficient recovery reserve");
    }
    const uint32_t head[] = { pass, nr };
    if (emit("S22BKH01", 8) || emit(head, sizeof(head)) || emit(runs, nr * sizeof(runs[0]))) return -1;
    for (uint32_t i = 0; i < nr; ++i) {
        off_t pos = (off_t)runs[i].first * BLOCK_BYTES;
        uint64_t left = (uint64_t)runs[i].count * BLOCK_BYTES;
        while (left) {
            size_t bytes = left < sizeof(buffer) ? (size_t)left : sizeof(buffer);
            if (read_before_end(fd, buffer, bytes, pos) != (ssize_t)bytes) return reject("short payload read");
            if (emit(buffer, bytes)) return -1;
            left -= bytes;
            pos += bytes;
        }
    }
    return 0;
}

int backup_pass(int fd, const unsigned char uuid[16], unsigned pass)
{
    return backup_pass_budget(fd,uuid,pass,0,0);
}

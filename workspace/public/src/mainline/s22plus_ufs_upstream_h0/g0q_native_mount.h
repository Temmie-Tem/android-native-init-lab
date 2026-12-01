/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * S22+ roadmap step 4c (report V19): a read-only, journal-free mount of native_data on the upstream stack.
 *
 * Included only by g0q_handover.c with G0Q_NATIVE_MOUNT, after the step-4b reads. The worker:
 *  1. requires the LU0 GPT digest it just read to be the pinned one;
 *  2. finds entry 41 through devtmpfs, opens it by device number and requires its exact geometry
 *     (4096-byte LBAs 12,115,456 - 62,305,023) on the same LU0 disk;
 *  3. reads the partition's first block with direct I/O and requires the pinned superblock block
 *     (the post-P463 state: needs_recovery set, no orphans), so a changed filesystem is never mounted;
 *  4. marks the LU0 disk read-only (ext4 then skips orphan cleanup and every error-info superblock
 *     write; the core write gate still refuses any SCSI write that is issued anyway);
 *  5. mounts ext4 in the kernel, outside every mount namespace, read-only with "noload" (the journal
 *     is not replayed or even read) and errors=remount-ro;
 *  6. hashes six fixed files of the original Debian root: each path is resolved beneath the mount
 *     without crossing any symlink or mount, must name a regular file before it is opened, and holds
 *     at most 4 MiB; the mount carries nodev, nosuid and noexec;
 *  7. drops the mount, proves the release by claiming the mounted device exclusively, and re-reads
 *     the superblock block through that claim: it must still be the pinned block.
 * Every step starts only before the budget ends (checked again after each call that can sleep).
 * Nothing is written, replayed or repaired.
 *
 * With G0Q_NATIVE_WRITE (report V20, step 4d) the first block is admitted by structure (magic, UUID,
 * features, size, no orphans) instead of one pinned digest, the read-only phase also reads the
 * previous marker, and after the proved read-only release the worker:
 *  8. opens the gate's write window (WRITE to LU 0 inside native_data only) and clears the disk's
 *     read-only flag;
 *  9. mounts ext4 read-write (nodiscard, noinit_itable, errors=remount-ro, nodev/nosuid/noexec):
 *     a filesystem that needs recovery has its journal replayed here, inside the partition;
 * 10. writes one 64-byte marker var/lib/g0q-mainline-4d (sequence = previous + 1, 16 random
 *     bytes, the previous marker's digest) and fsyncs it;
 * 11. drops the mount, proves the release, closes the window, marks the disk read-only again and
 *     re-reads the first block, which must now be clean (no recovery needed, state clean);
 * 12. mounts read-only again and reads the marker back; it must be the bytes written.
 */
#include <linux/fs_context.h>
#include <linux/mount.h>
#include <linux/namei.h>
#include <linux/slab.h>

#define G0Q_NATIVE_PARTNO	41
#define G0Q_NATIVE_START	12115456ULL	/* 4096-byte LBAs */
#define G0Q_NATIVE_BLOCKS	50189568ULL
#define G0Q_NATIVE_FILE_MAX	(4U << 20)
#define G0Q_NATIVE_CHUNK	(64U << 10)
#define G0Q_NATIVE_LOOKUP	(LOOKUP_NO_SYMLINKS | LOOKUP_NO_MAGICLINKS | LOOKUP_NO_XDEV | LOOKUP_BENEATH)

#ifdef G0Q_NATIVE_WRITE
#include <linux/random.h>
#define G0Q_MARKER_DIR		"var/lib"
#define G0Q_MARKER_NAME		"g0q-mainline-4d"
#define G0Q_MARKER_BYTES	64
#define G0Q_MARKER_PREV_MAX	0xfffffffdU	/* a previous sequence; the next one is at most ... */
#define G0Q_MARKER_SEQ_MAX	0xfffffffeU	/* ... this, which the read-back still accepts */
/* The gate's window stops admitting window writes this long before the budget ends. */
#define G0Q_WINDOW_MARGIN_NS	NSEC_PER_SEC
static const u8 g0q_marker_magic[8] = "G0Q4D001";
static const u8 g0q_native_uuid[16] = {
	0xcc, 0xb7, 0xf5, 0xc4, 0x8b, 0xcc, 0x4a, 0xff, 0x80, 0xe7, 0xf4, 0xf1, 0xa4, 0x07, 0x1c, 0x2e
};
extern void g0q_gate_write_window(u64 until);
extern void g0q_gate_write_snapshot(u32 out[2]);
/* The list digest of the six original-root files (link_wire.NATIVE_FILES_SHA256), required before any write. */
static const u8 g0q_files_pinned[SHA256_DIGEST_SIZE] = {
	0x6e, 0x1d, 0x42, 0x68, 0xa6, 0x1d, 0xab, 0xa2, 0x84, 0xec, 0x87, 0x87, 0xe4, 0x7f, 0xb5, 0x43,
	0x0e, 0xe2, 0x6c, 0xaf, 0x7d, 0x99, 0xc8, 0x6c, 0xd6, 0x6b, 0x28, 0xd2, 0xdd, 0x26, 0x7b, 0x49
};
#define G0Q_FILES_BYTES		3594691U
/* A kthread's last fput() is deferred: the claim is yielded synchronously so the next mount can take it. */
#define g0q_claim_put(f)	bdev_fput(f)

/* The retained native_data filesystem by structure: the block holds the superblock at byte 1024. */
static bool g0q_super_ok(const u8 *b, bool clean_only)
{
	const u8 *s = b + 1024;
	u32 incompat = get_unaligned_le32(s + 0x60);

	return get_unaligned_le16(s + 0x38) == 0xef53 && !memcmp(s + 0x68, g0q_native_uuid, 16) &&
	       get_unaligned_le32(s + 0x5c) == 0x2c && get_unaligned_le32(s + 0x64) == 0x46b &&
	       (incompat == 0x2c2 || (!clean_only && incompat == 0x2c6)) &&
	       get_unaligned_le32(s + 0x04) == G0Q_NATIVE_BLOCKS && get_unaligned_le32(s + 0x150) == 0 &&
	       get_unaligned_le32(s + 0x18) == 2 && get_unaligned_le32(s + 0xe8) == 0 &&
	       /* state valid without errors; the internal journal (inode 8, no device or UUID); the
		* retained default mount options and no stored mount-option string */
	       get_unaligned_le16(s + 0x3a) == 1 && get_unaligned_le32(s + 0xe0) == 8 &&
	       get_unaligned_le32(s + 0xe4) == 0 && !memchr_inv(s + 0xd0, 0, 16) &&
	       get_unaligned_le32(s + 0x100) == 0x0c && !memchr_inv(s + 0x200, 0, 64);
}

/* One direct read of a whole block into a page the caller owns; the budget is checked last. */
static int g0q_read_page(struct file *file, u64 lba, void *page, u64 until)
{
	struct kvec kv = { .iov_base = page, .iov_len = G0Q_BLOCK };
	struct iov_iter iter;
	struct kiocb kiocb;
	ssize_t n;

	init_sync_kiocb(&kiocb, file);
	kiocb.ki_flags |= IOCB_DIRECT;
	kiocb.ki_pos = lba * G0Q_BLOCK;
	iov_iter_kvec(&iter, ITER_DEST, &kv, 1, G0Q_BLOCK);
	if (ktime_get_boottime_ns() >= until)
		return -ETIMEDOUT;
	n = vfs_iocb_iter_read(file, &kiocb, &iter);
	return n == G0Q_BLOCK ? 0 : (n < 0 ? (int)n : -EIO);
}
#else
#define g0q_claim_put(f)	fput(f)
#endif

static const u8 g0q_gpt_pinned[SHA256_DIGEST_SIZE] = {
	0xa0, 0xde, 0x44, 0x21, 0x7c, 0x34, 0x30, 0x9c,
	0xf8, 0x39, 0x7e, 0x5e, 0xcc, 0xc7, 0x71, 0xc6,
	0x47, 0xd0, 0x6b, 0x07, 0xf6, 0xe8, 0x89, 0x26,
	0x54, 0x91, 0xec, 0xe1, 0xf9, 0x38, 0xc5, 0x53
};

#ifndef G0Q_NATIVE_WRITE
static const u8 g0q_super_pinned[SHA256_DIGEST_SIZE] = {
#ifdef G0Q_NATIVE_CENSUS
	0xef, 0x8b, 0x80, 0xbf, 0x24, 0x5e, 0x5e, 0x22,
	0x4b, 0x55, 0x83, 0xe3, 0x32, 0x6d, 0xf7, 0x86,
	0x6c, 0xb8, 0xb1, 0x93, 0x36, 0xe4, 0x20, 0xd9,
	0x45, 0xab, 0x7e, 0xa2, 0x5e, 0x7e, 0x34, 0x7b
#else
	0x81, 0x48, 0x16, 0x07, 0x23, 0xb3, 0xbb, 0xfe,
	0xec, 0xf0, 0x83, 0x52, 0x7e, 0x3a, 0xf7, 0x4d,
	0xc7, 0xf7, 0x9e, 0xfc, 0xee, 0x86, 0x4c, 0xee,
	0x38, 0xbd, 0xcf, 0x62, 0xab, 0x14, 0xa8, 0xd6
#endif
};
#endif

/* Original Debian root members (rootfs.tar 8b119203), unchanged by every later package step. */
static const char *const g0q_native_files[] = {
	"etc/debian_version",
	"usr/lib/os-release",
	"usr/sbin/init",
	"usr/lib/aarch64-linux-gnu/libc.so.6",
	"usr/bin/dpkg",
	"usr/bin/bash",
};

static int g0q_hash_one(struct file *f, void *buf, u8 digest[SHA256_DIGEST_SIZE], u32 *bytes, u64 until)
{
	struct inode *inode = file_inode(f);
	struct sha256_ctx ctx;
	loff_t pos = 0, size;
	ssize_t n;

	if (!S_ISREG(inode->i_mode))
		return -EINVAL;
	size = i_size_read(inode);
	if (size < 0 || size > G0Q_NATIVE_FILE_MAX)
		return -EFBIG;
	sha256_init(&ctx);
	while (pos < size) {
		if (ktime_get_boottime_ns() >= until)
			return -ETIMEDOUT;
		n = kernel_read(f, buf, min_t(loff_t, G0Q_NATIVE_CHUNK, size - pos), &pos);
		if (n <= 0)
			return n < 0 ? (int)n : -EIO;
		sha256_update(&ctx, buf, n);
	}
	sha256_final(&ctx, digest);
	*bytes += (u32)size;
	return 0;
}

/* The ordered list digest: SHA-256 over the concatenated per-file SHA-256 digests. */
static int g0q_hash_files(struct vfsmount *mnt, u64 until)
{
	struct sha256_ctx all;
	u8 one[SHA256_DIGEST_SIZE];
	void *buf = kmalloc(G0Q_NATIVE_CHUNK, GFP_KERNEL);
	unsigned int i;
	int rc = 0;

	if (!buf)
		return -ENOMEM;
	sha256_init(&all);
	for (i = 0; i < ARRAY_SIZE(g0q_native_files) && !rc; i++) {
		struct path path;
		struct file *f;

		if (ktime_get_boottime_ns() >= until) {
			rc = -ETIMEDOUT;
			break;
		}
		/* The type is checked on the dentry: a FIFO or device node is never opened. */
		rc = vfs_path_lookup(mnt->mnt_root, mnt, g0q_native_files[i], G0Q_NATIVE_LOOKUP, &path);
		if (rc)
			break;
		if (!d_is_reg(path.dentry)) {
			path_put(&path);
			rc = -EINVAL;
			break;
		}
		if (ktime_get_boottime_ns() >= until) {	/* the lookup may return after the budget */
			path_put(&path);
			rc = -ETIMEDOUT;
			break;
		}
		f = dentry_open(&path, O_RDONLY | O_LARGEFILE, current_cred());
		path_put(&path);
		if (IS_ERR(f)) {
			rc = PTR_ERR(f);
			break;
		}
		rc = g0q_hash_one(f, buf, one, &work.files_bytes, until);
		fput(f);
		if (!rc) {
			sha256_update(&all, one, sizeof(one));
			work.files_count++;
		}
	}
	kfree(buf);
	if (!rc)
		sha256_final(&all, work.files);
	return rc;
}

/* The partition by its devtmpfs name, opened by number; the scan and the node follow the disk. */
static struct file *g0q_native_open(const char *path, dev_t *dev, u64 until)
{
	struct file *part;
	int rc;

	for (;;) {
		if (ktime_get_boottime_ns() >= until)
			return ERR_PTR(-ETIMEDOUT);
		rc = lookup_bdev(path, dev);
		if (!rc && ktime_get_boottime_ns() < until) {
			part = bdev_file_open_by_dev(*dev, BLK_OPEN_READ, NULL, NULL);
			if (!IS_ERR(part))
				return part;
		}
		msleep(20);
	}
}

/* ext4 holds its device exclusively until its superblock is released (a kthread's last mntput
 * completes in delayed work): an exclusive claim succeeds only after the unmount finished. */
static struct file *g0q_native_claim(dev_t dev, u64 until)
{
	struct file *f;

	for (;;) {
		if (ktime_get_boottime_ns() >= until)
			return ERR_PTR(-ETIMEDOUT);
		f = bdev_file_open_by_dev(dev, BLK_OPEN_READ | BLK_OPEN_EXCL, &work, NULL);
		if (!IS_ERR(f) || PTR_ERR(f) != -EBUSY)
			return f;
		msleep(10);
	}
}

static struct vfsmount *g0q_native_mount(const char *path, bool rw)
{
	struct file_system_type *type = get_fs_type("ext4");
	struct fs_context *fc;
	struct vfsmount *mnt;
	int rc;

	if (!type)
		return ERR_PTR(-ENODEV);
	fc = fs_context_for_mount(type, rw ? 0 : SB_RDONLY);
	module_put(type->owner);	/* put_filesystem(): the context holds its own reference */
	if (IS_ERR(fc))
		return ERR_CAST(fc);
	rc = vfs_parse_fs_string(fc, "source", path);
	if (!rc && !rw)
		rc = vfs_parse_fs_string(fc, "noload", NULL);
	if (!rc && rw)	/* no discard, no lazy inode-table zeroing: only ordinary writes */
		rc = vfs_parse_fs_string(fc, "nodiscard", NULL);
	if (!rc && rw)
		rc = vfs_parse_fs_string(fc, "noinit_itable", NULL);
	if (!rc)
		rc = vfs_parse_fs_string(fc, "errors", "remount-ro");
	mnt = rc ? ERR_PTR(rc) : fc_mount(fc);
	put_fs_context(fc);
	return mnt;
}

#ifdef G0Q_NATIVE_WRITE
/*
 * The marker entry under the existing directory var/lib: absent (-ENOENT), empty (-ENODATA: a write
 * interrupted after the create), or one 64-byte regular file with a single link, the magic and a
 * sequence of at most `max_seq`. Anything else is refused and never overwritten.
 */
static int g0q_marker_read(struct vfsmount *mnt, u8 rec[G0Q_MARKER_BYTES], u32 max_seq, u64 until)
{
	struct path dir, path;
	struct inode *inode;
	struct file *f;
	loff_t pos = 0, size;
	ssize_t n;
	int rc;

	if (ktime_get_boottime_ns() >= until)
		return -ETIMEDOUT;
	rc = vfs_path_lookup(mnt->mnt_root, mnt, G0Q_MARKER_DIR, G0Q_NATIVE_LOOKUP, &dir);
	if (rc)
		return rc == -ENOENT ? -ENOTDIR : rc;
	rc = d_is_dir(dir.dentry) ? 0 : -ENOTDIR;
	path_put(&dir);
	if (rc)
		return rc;
	if (ktime_get_boottime_ns() >= until)
		return -ETIMEDOUT;
	rc = vfs_path_lookup(mnt->mnt_root, mnt, G0Q_MARKER_DIR "/" G0Q_MARKER_NAME, G0Q_NATIVE_LOOKUP, &path);
	if (rc)
		return rc;
	inode = d_inode(path.dentry);
	size = i_size_read(inode);
	if (!d_is_reg(path.dentry) || inode->i_nlink != 1 || (size != 0 && size != G0Q_MARKER_BYTES)) {
		path_put(&path);
		return -EBADMSG;
	}
	if (!size) {
		path_put(&path);
		return -ENODATA;
	}
	if (ktime_get_boottime_ns() >= until) {
		path_put(&path);
		return -ETIMEDOUT;
	}
	f = dentry_open(&path, O_RDONLY | O_LARGEFILE, current_cred());
	path_put(&path);
	if (IS_ERR(f))
		return PTR_ERR(f);
	n = kernel_read(f, rec, G0Q_MARKER_BYTES, &pos);
	fput(f);
	if (n != G0Q_MARKER_BYTES)
		return n < 0 ? (int)n : -EIO;
	if (memcmp(rec, g0q_marker_magic, sizeof(g0q_marker_magic)) ||
	    get_unaligned_le64(rec + 8) > max_seq)
		return -EBADMSG;
	return 0;
}

/*
 * The new marker: magic, sequence, 16 random bytes, the previous marker's digest (zeros if none).
 * After the replay the entry must still be what the read-only phase saw (absent, empty, or the same
 * 64 bytes); it is then overwritten in place (no truncation) or created exclusively, and fsynced.
 */
static int g0q_marker_write(struct vfsmount *mnt, u32 seq, u64 until)
{
	u8 rec[G0Q_MARKER_BYTES], now[G0Q_MARKER_BYTES], digest[SHA256_DIGEST_SIZE];
	struct path dir;
	struct file *f;
	loff_t pos = 0;
	ssize_t n;
	int rc, flags;

	memcpy(rec, g0q_marker_magic, sizeof(g0q_marker_magic));
	put_unaligned_le64(seq, rec + 8);
	get_random_bytes(rec + 16, 16);
	if (work.prev_rc)
		memset(rec + 32, 0, SHA256_DIGEST_SIZE);
	else
		memcpy(rec + 32, work.prev, SHA256_DIGEST_SIZE);
	rc = g0q_marker_read(mnt, now, G0Q_MARKER_PREV_MAX, until);
	if (rc != work.prev_rc)
		return rc == -ETIMEDOUT ? rc : -ESTALE;
	if (!rc) {
		sha256(now, sizeof(now), digest);
		if (memcmp(digest, work.prev, SHA256_DIGEST_SIZE))
			return -ESTALE;
	}
	flags = O_WRONLY | O_NOFOLLOW | O_LARGEFILE | (rc == -ENOENT ? O_CREAT | O_EXCL : 0);
	if (ktime_get_boottime_ns() >= until)
		return -ETIMEDOUT;
	rc = vfs_path_lookup(mnt->mnt_root, mnt, G0Q_MARKER_DIR, G0Q_NATIVE_LOOKUP, &dir);
	if (rc)
		return rc;
	if (!d_is_dir(dir.dentry) || ktime_get_boottime_ns() >= until) {
		rc = d_is_dir(dir.dentry) ? -ETIMEDOUT : -ENOTDIR;
		path_put(&dir);
		return rc;
	}
	f = file_open_root(&dir, G0Q_MARKER_NAME, flags, 0644);
	path_put(&dir);
	if (IS_ERR(f))
		return PTR_ERR(f);
	if (!S_ISREG(file_inode(f)->i_mode) || file_inode(f)->i_nlink != 1) {
		fput(f);
		return -EINVAL;
	}
	if (ktime_get_boottime_ns() >= until) {
		fput(f);
		return -ETIMEDOUT;
	}
	n = kernel_write(f, rec, sizeof(rec), &pos);
	rc = n == sizeof(rec) ? 0 : (n < 0 ? (int)n : -EIO);
	if (!rc && ktime_get_boottime_ns() >= until)
		rc = -ETIMEDOUT;
	if (!rc)
		rc = vfs_fsync(f, 0);
	fput(f);
	if (!rc) {
		sha256(rec, sizeof(rec), work.new);
		work.new_seq = seq;
	}
	return rc;
}

/* A mount of the checked device only: the name is re-checked, then the mounted device. */
static struct vfsmount *g0q_native_remount(const char *path, dev_t dev, bool rw, dev_t *mounted, u64 until)
{
	struct vfsmount *mnt;
	dev_t again = 0;

	if (ktime_get_boottime_ns() >= until)
		return ERR_PTR(-ETIMEDOUT);
	if (lookup_bdev(path, &again) || again != dev)
		return ERR_PTR(-ESTALE);
	if (ktime_get_boottime_ns() >= until)
		return ERR_PTR(-ETIMEDOUT);
	mnt = g0q_native_mount(path, rw);
	if (IS_ERR(mnt))
		return mnt;
	mnt->mnt_flags |= MNT_NODEV | MNT_NOSUID | MNT_NOEXEC;
	*mounted = mnt->mnt_sb->s_bdev ? mnt->mnt_sb->s_bdev->bd_dev : 0;
	return mnt;
}

/* Step 4d: the read-write phase after the proved read-only release. */
static int g0q_native_write(struct gendisk *disk, const char *path, dev_t dev, u64 until)
{
	u32 seq = work.prev_rc ? 1 : work.prev_seq + 1;	/* prev_seq <= G0Q_MARKER_PREV_MAX */
	struct vfsmount *mnt;
	struct file *claim;
	dev_t mounted = 0;
	u8 rec[G0Q_MARKER_BYTES];
	void *page;
	int rc;

	if (ktime_get_boottime_ns() >= until)
		return work.rw_mount_rc = -ETIMEDOUT;
	/*
	 * The gate itself refuses window writes from one second before the budget ends, whatever the
	 * worker is doing. The window bounds admission: an admitted write may arrive later.
	 */
	g0q_gate_write_window(until - G0Q_WINDOW_MARGIN_NS);
	set_disk_ro(disk, false);
	mnt = g0q_native_remount(path, dev, true, &mounted, until);
	if (IS_ERR(mnt)) {
		rc = work.rw_mount_rc = PTR_ERR(mnt);
		g0q_gate_write_window(0);
		set_disk_ro(disk, true);
		return rc;
	}
	/* A filesystem that needs recovery has had its journal replayed by this mount. */
	work.rw_mount_rc = mounted == dev && !sb_rdonly(mnt->mnt_sb) ? 0 : -EXDEV;
	if (!work.rw_mount_rc) {
		work.step = STEP_RWMOUNT;
		publish();
		work.write_rc = g0q_marker_write(mnt, seq, until);
		if (!work.write_rc) {
			work.step = STEP_WRITTEN;
			publish();
		}
	}
	rc = work.rw_mount_rc ? work.rw_mount_rc : work.write_rc;
	mntput(mnt);
	/* ext4 writes its superblock while releasing: the window closes only after the release. */
	claim = g0q_native_claim(mounted, until);
	work.rw_release_rc = IS_ERR(claim) ? PTR_ERR(claim) : 0;
	g0q_gate_write_window(0);
	set_disk_ro(disk, true);
	if (IS_ERR(claim))
		return rc ? rc : work.rw_release_rc;
	if (work.rw_mount_rc) {
		g0q_claim_put(claim);
		return rc;
	}
	page = (void *)__get_free_page(GFP_KERNEL);
	work.clean_rc = page ? g0q_read_page(claim, 0, page, until) : -ENOMEM;
	if (!work.clean_rc) {
		sha256(page, G0Q_BLOCK, work.sb2);
		work.incompat2 = get_unaligned_le32(page + 1024 + 0x60);
		work.state2 = get_unaligned_le16(page + 1024 + 0x3a);
		if (!g0q_super_ok(page, true) || (work.state2 & 3) != 1)
			work.clean_rc = -EUCLEAN;
	}
	if (page)
		free_page((unsigned long)page);
	g0q_claim_put(claim);
	if (rc || work.clean_rc)
		return rc ? rc : work.clean_rc;
	work.step = STEP_CLEAN;
	publish();

	/* Read the marker back through a fresh read-only mount. */
	mnt = g0q_native_remount(path, dev, false, &mounted, until);
	if (IS_ERR(mnt))
		return work.verify_rc = PTR_ERR(mnt);
	if (mounted != dev || !sb_rdonly(mnt->mnt_sb)) {
		work.verify_rc = -EXDEV;
	} else {
		work.verify_rc = g0q_marker_read(mnt, rec, G0Q_MARKER_SEQ_MAX, until);
		if (!work.verify_rc) {
			u8 digest[SHA256_DIGEST_SIZE];

			sha256(rec, sizeof(rec), digest);
			if (memcmp(digest, work.new, SHA256_DIGEST_SIZE))
				work.verify_rc = -ESTALE;
		}
	}
	mntput(mnt);
	claim = g0q_native_claim(mounted, until);
	work.verify_release_rc = IS_ERR(claim) ? PTR_ERR(claim) : 0;
	if (!IS_ERR(claim))
		g0q_claim_put(claim);
	return work.verify_rc ? work.verify_rc : work.verify_release_rc;
}
#endif

/* Returns the first failure; every field it reached stays in the report. */
static int g0q_native(struct file *lu0, u64 until)
{
	struct gendisk *disk = file_bdev(lu0)->bd_disk;
	struct block_device *bdev;
	struct vfsmount *mnt;
	struct file *part, *claim;
	char path[DISK_NAME_LEN + 8];
	dev_t dev = 0, mounted;
	int rc;

	if (memcmp(work.gpt, g0q_gpt_pinned, SHA256_DIGEST_SIZE))
		return work.part_rc = -ESTALE;
	snprintf(path, sizeof(path), "/dev/%s%d", disk->disk_name, G0Q_NATIVE_PARTNO);
	part = g0q_native_open(path, &dev, until);
	if (IS_ERR(part))
		return work.part_rc = PTR_ERR(part);
	bdev = file_bdev(part);
	work.part_start = (u32)min_t(u64, get_start_sect(bdev) >> 3, U32_MAX);
	work.part_blocks = (u32)min_t(u64, bdev_nr_sectors(bdev) >> 3, U32_MAX);
	if (!bdev_is_partition(bdev) || bdev_partno(bdev) != G0Q_NATIVE_PARTNO || bdev->bd_disk != disk ||
	    get_start_sect(bdev) != G0Q_NATIVE_START << 3 || bdev_nr_sectors(bdev) != G0Q_NATIVE_BLOCKS << 3) {
		rc = work.part_rc = -ENXIO;
		goto out_part;
	}
	work.part_rc = 0;
	work.step = STEP_PART;
	publish();

#ifdef G0Q_NATIVE_WRITE
	{
		void *page = (void *)__get_free_page(GFP_KERNEL);

		rc = page ? g0q_read_page(part, 0, page, until) : -ENOMEM;
		if (!rc) {
			sha256(page, G0Q_BLOCK, work.sb);
			if (!g0q_super_ok(page, false))
				rc = -ESTALE;
		}
		if (page)
			free_page((unsigned long)page);
		work.sb_rc = rc;
	}
#else
	rc = work.sb_rc = read_digest(part, 0, G0Q_BLOCK, work.sb, until);
	if (!rc && memcmp(work.sb, g0q_super_pinned, SHA256_DIGEST_SIZE))
		rc = work.sb_rc = -ESTALE;
#endif
	if (rc)
		goto out_part;
	if (ktime_get_boottime_ns() >= until) {	/* the read may return after the budget */
		rc = -ETIMEDOUT;
		goto out_part;
	}
	set_disk_ro(disk, true);
	work.ro = bdev_read_only(bdev);
	if (!work.ro) {
		rc = -EROFS;
		goto out_part;
	}
	work.step = STEP_SUPER;
	publish();

	if (ktime_get_boottime_ns() >= until) {
		rc = work.mount_rc = -ETIMEDOUT;
		goto out_part;
	}
	/*
	 * ext4 resolves the name again. The RAM root runs only init and the observer, which never
	 * change /dev after mounting devtmpfs, and devtmpfs nodes follow their devices. The name is
	 * re-checked just before the mount and the mounted device after it; every candidate device is
	 * a UFS LU behind the same write gate, so a mismatch can only cost the run (-ESTALE before the
	 * mount, -EXDEV after it).
	 */
	{
		dev_t again = 0;

		if (lookup_bdev(path, &again) || again != dev) {
			rc = work.mount_rc = -ESTALE;
			goto out_part;
		}
		if (ktime_get_boottime_ns() >= until) {
			rc = work.mount_rc = -ETIMEDOUT;
			goto out_part;
		}
	}
	mnt = g0q_native_mount(path, false);
	if (IS_ERR(mnt)) {
		rc = work.mount_rc = PTR_ERR(mnt);
		goto out_part;
	}
	/* No device node, set-id or execution through this mount (it is never attached anywhere). */
	mnt->mnt_flags |= MNT_NODEV | MNT_NOSUID | MNT_NOEXEC;
	/* The path was only a name: the mounted filesystem must sit on the partition checked above. */
	mounted = mnt->mnt_sb->s_bdev ? mnt->mnt_sb->s_bdev->bd_dev : 0;
	work.mount_rc = mounted == dev && sb_rdonly(mnt->mnt_sb) ? 0 : -EXDEV;
	if (!work.mount_rc) {
		work.step = STEP_MOUNTED;
		publish();
		work.files_rc = g0q_hash_files(mnt, until);
#ifdef G0Q_NATIVE_WRITE
		/* The retained Debian files are checked here, before anything can be written. */
		if (!work.files_rc && (memcmp(work.files, g0q_files_pinned, SHA256_DIGEST_SIZE) ||
				       work.files_bytes != G0Q_FILES_BYTES))
			work.files_rc = -ESTALE;
#endif
		if (!work.files_rc) {
#ifdef G0Q_NATIVE_CENSUS
			work.census_rc = census_tree(mnt, &work.census, until);
#endif
			work.step = STEP_FILES;
			publish();
#ifdef G0Q_NATIVE_WRITE
			{
				u8 rec[G0Q_MARKER_BYTES];

				work.prev_rc = g0q_marker_read(mnt, rec, G0Q_MARKER_PREV_MAX, until);
				if (!work.prev_rc) {
					sha256(rec, sizeof(rec), work.prev);
					work.prev_seq = (u32)get_unaligned_le64(rec + 8);
				}
			}
#endif
		}
	}
	rc = work.mount_rc ? work.mount_rc : work.files_rc;
#ifdef G0Q_NATIVE_WRITE
	if (!rc && work.prev_rc && work.prev_rc != -ENOENT && work.prev_rc != -ENODATA)
		rc = work.prev_rc;	/* an unreadable or foreign marker is never overwritten */
#endif
	mntput(mnt);
	fput(part);

	/* The release is proved on the device ext4 actually held; after a mismatch nothing is re-read. */
	claim = g0q_native_claim(mounted, until);
	work.umount_rc = IS_ERR(claim) ? PTR_ERR(claim) : 0;
	if (IS_ERR(claim))
		return rc ? rc : work.umount_rc;
	if (work.mount_rc) {
		g0q_claim_put(claim);
		return rc;
	}
	work.sb_after_rc = read_digest(claim, 0, G0Q_BLOCK, work.sb_after, until);
#ifdef G0Q_NATIVE_WRITE
	/* The read-only phase changed nothing: the block is the one admitted above. */
	if (!work.sb_after_rc && memcmp(work.sb_after, work.sb, SHA256_DIGEST_SIZE))
		work.sb_after_rc = -ESTALE;
	g0q_claim_put(claim);
	if (rc || work.sb_after_rc)
		return rc ? rc : work.sb_after_rc;
	work.step = STEP_RELEASED;
	publish();
	return g0q_native_write(disk, path, dev, until);
#else
	if (!work.sb_after_rc && memcmp(work.sb_after, g0q_super_pinned, SHA256_DIGEST_SIZE))
		work.sb_after_rc = -ESTALE;
	fput(claim);
	return rc ? rc : work.sb_after_rc;
#endif

out_part:
	fput(part);
	return rc;
}

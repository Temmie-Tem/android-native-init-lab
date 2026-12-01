/* Fixed read-only installation census, host-built prototype. */
#include <linux/namei.h>
#include <linux/unaligned.h>
#include <linux/mount.h>
#include <linux/slab.h>
#include <linux/ktime.h>
#include <linux/delayed_call.h>
#include <crypto/sha2.h>
struct census_row {
	const char *name;
	const char *link;
	u32 mode, uid, gid, size;
	u8 digest[32];
	bool critical;
};
#include "tree-data.h"

struct census_stats {
	u32 inspected, matched, missing, changed, critical_bad;
	u32 unknown_roots, names, hashed, directories;
#ifdef G0Q_CENSUS_PATHS
	u32 differing_rows[8];
	struct { u32 parent, hi, lo; } unlisted_paths[80];
#endif
};

struct census_dir {
	struct dir_context ctx;
	struct census_stats *stats;
	const char *prefix;
	char *relative;
	u32 parent_id;
	u64 end;
	int error;
};

static bool census_known(const char *path)
{
	size_t lo = 0, hi = ARRAY_SIZE(census_rows);
	while (lo < hi) {
		size_t mid = lo + (hi - lo) / 2;
		int cmp = strcmp(census_rows[mid].name, path);
		if (!cmp)
			return true;
		if (cmp < 0)
			lo = mid + 1;
		else
			hi = mid;
	}
	return false;
}

static bool census_entry(struct dir_context *ctx, const char *name, int len,
			 loff_t pos, u64 ino, unsigned int type)
{
	struct census_dir *dir = container_of(ctx, struct census_dir, ctx);
	int n;
	if ((len == 1 && name[0] == '.') || (len == 2 && !memcmp(name, "..", 2)))
		return true;
	if (ktime_get_boottime_ns() >= dir->end) {
		dir->error = -ETIMEDOUT;
		return false;
	}
	if (len < 1 || len > NAME_MAX || ++dir->stats->names > 20000) {
		dir->error = -EOVERFLOW;
		return false;
	}
	n = snprintf(dir->relative, PATH_MAX, "%s%s%.*s", dir->prefix, *dir->prefix ? "/" : "", len, name);
	if (n >= PATH_MAX) {
		dir->error = -ENAMETOOLONG;
		return false;
	}
	if (!census_known(dir->relative)) {
#ifdef G0Q_CENSUS_PATHS
		u32 slot = dir->stats->unknown_roots;
		if (slot < ARRAY_SIZE(dir->stats->unlisted_paths)) {
			u8 digest[SHA256_DIGEST_SIZE];
			sha256(dir->relative, n, digest);
			dir->stats->unlisted_paths[slot].parent = dir->parent_id;
			dir->stats->unlisted_paths[slot].hi = get_unaligned_be32(digest);
			dir->stats->unlisted_paths[slot].lo = get_unaligned_be32(digest + 4);
		}
#endif
		++dir->stats->unknown_roots;
	}
	return true;
}

static int census_directory(struct path *path, struct census_dir *dir, const char *prefix, u32 parent_id)
{
	struct file *file;
	int rc;
	if (ktime_get_boottime_ns() >= dir->end)
		return -ETIMEDOUT;
	file = dentry_open(path, O_RDONLY | O_DIRECTORY, current_cred());
	if (IS_ERR(file))
		return PTR_ERR(file);
	dir->prefix = prefix;
	dir->parent_id = parent_id;
	dir->ctx.pos = 0;
	do {
		loff_t before = dir->ctx.pos;
		if (ktime_get_boottime_ns() >= dir->end) {
			rc = -ETIMEDOUT;
			break;
		}
		rc = iterate_dir(file, &dir->ctx);
		if (before == dir->ctx.pos)
			break;
	} while (!rc && !dir->error);
	fput(file);
	if (!rc && !dir->error)
		++dir->stats->directories;
	return rc ? rc : dir->error;
}

static int census_contents(struct path *path, const struct census_row *row, u8 *chunk,
			   struct census_dir *dir, bool *match)
{
	struct sha256_ctx hash;
	u8 digest[SHA256_DIGEST_SIZE];
	struct file *file;
	loff_t pos = 0;
	int rc = 0;
	if (row->size > (8U << 20) || dir->stats->hashed > (512U << 20) - row->size)
		return -EFBIG;
	if (ktime_get_boottime_ns() >= dir->end)
		return -ETIMEDOUT;
	file = dentry_open(path, O_RDONLY | O_LARGEFILE, current_cred());
	if (IS_ERR(file))
		return PTR_ERR(file);
	sha256_init(&hash);
	while (pos < row->size) {
		ssize_t n;
		if (ktime_get_boottime_ns() >= dir->end) {
			rc = -ETIMEDOUT;
			break;
		}
		n = kernel_read(file, chunk, min_t(loff_t, SZ_64K, row->size - pos), &pos);
		if (n <= 0) {
			rc = n < 0 ? n : -EIO;
			break;
		}
		sha256_update(&hash, chunk, n);
		dir->stats->hashed += n;
	}
	if (!rc) {
		sha256_final(&hash, digest);
		*match = !memcmp(digest, row->digest, sizeof(digest));
	}
	fput(file);
	return rc;
}

static int census_tree(struct vfsmount *mount, struct census_stats *stats, u64 end)
{
	struct path path = { .mnt = mount, .dentry = mount->mnt_root };
	struct census_dir dir = { .ctx.actor = census_entry, .end = end, .stats = stats };
	u8 *chunk;
	int rc;
	size_t i;
	if (!sb_rdonly(mount->mnt_sb) || !(mount->mnt_flags & MNT_NOEXEC) ||
	    !(mount->mnt_flags & MNT_NODEV) || !(mount->mnt_flags & MNT_NOSUID) ||
	    strcmp(mount->mnt_sb->s_type->name, "ext4"))
		return -EPERM;
	chunk = kmalloc(SZ_64K, GFP_KERNEL);
	dir.relative = kmalloc(PATH_MAX, GFP_KERNEL);
	rc = chunk && dir.relative ? census_directory(&path, &dir, "", ARRAY_SIZE(census_rows) + 1) : -ENOMEM;
	for (i = 0; !rc && i < ARRAY_SIZE(census_rows); ++i) {
		const struct census_row *row = &census_rows[i];
		struct inode *inode;
		bool match;
		if (ktime_get_boottime_ns() >= end) {
			rc = -ETIMEDOUT;
			break;
		}
		rc = vfs_path_lookup(mount->mnt_root, mount, row->name,
			LOOKUP_BENEATH | LOOKUP_NO_XDEV | LOOKUP_NO_MAGICLINKS | LOOKUP_NO_SYMLINKS, &path);
		if (rc == -ENOENT || rc == -ENOTDIR || rc == -ELOOP) {
#ifdef G0Q_CENSUS_PATHS
			if (stats->missing + stats->changed < ARRAY_SIZE(stats->differing_rows))
				stats->differing_rows[stats->missing + stats->changed] = (i + 1) | BIT(16);
#endif
			++stats->missing;
			stats->critical_bad += row->critical;
			++stats->inspected;
			rc = 0;
			continue;
		}
		if (rc)
			break;
		inode = d_inode(path.dentry);
		match = path.mnt == mount && inode->i_sb == mount->mnt_sb &&
			inode->i_mode == row->mode && i_uid_read(inode) == row->uid &&
			i_gid_read(inode) == row->gid;
		if (ktime_get_boottime_ns() >= end) {
			rc = -ETIMEDOUT;
		} else if (match && S_ISREG(row->mode)) {
			match = i_size_read(inode) == row->size;
			if (match)
				rc = census_contents(&path, row, chunk, &dir, &match);
		} else if (match && S_ISLNK(row->mode)) {
			DEFINE_DELAYED_CALL(done);
			const char *dest = vfs_get_link(path.dentry, &done);
			if (IS_ERR(dest))
				rc = PTR_ERR(dest);
			else
				match = !strcmp(row->link, dest);
			do_delayed_call(&done);
		} else if (match && S_ISDIR(row->mode)) {
			rc = census_directory(&path, &dir, row->name, i + 1);
		}
		path_put(&path);
		if (!rc) {
			++stats->inspected;
			if (match)
				++stats->matched;
			else {
#ifdef G0Q_CENSUS_PATHS
				if (stats->missing + stats->changed < ARRAY_SIZE(stats->differing_rows))
					stats->differing_rows[stats->missing + stats->changed] = i + 1;
#endif
				++stats->changed;
				stats->critical_bad += row->critical;
			}
		}
	}
	/* Some archives omit parent directories as explicit members. Inspect each
	 * such directory too. Its metadata has no archive row to admit it. */
	for (i = 0; !rc && i < ARRAY_SIZE(census_implicit_dirs); ++i) {
		if (ktime_get_boottime_ns() >= end) {
			rc = -ETIMEDOUT;
			break;
		}
		rc = vfs_path_lookup(mount->mnt_root, mount, census_implicit_dirs[i],
			LOOKUP_DIRECTORY | LOOKUP_BENEATH | LOOKUP_NO_XDEV | LOOKUP_NO_MAGICLINKS | LOOKUP_NO_SYMLINKS, &path);
		if (!rc) {
			rc = census_directory(&path, &dir, census_implicit_dirs[i], ARRAY_SIZE(census_rows) + 2 + i);
			path_put(&path);
		}
	}
	kfree(dir.relative);
	kfree(chunk);
	return rc;
}

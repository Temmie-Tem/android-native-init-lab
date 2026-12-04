/* SPDX-License-Identifier: GPL-2.0-only */
/* Included after media admission in the M4 composite. The loader must be RAM
 * PID 1. Its original mm is exclusive to the opening step; after exec PID 1
 * can only seal. Module arguments run before owner binding and cannot open. */
#include <linux/mm.h>
#include <linux/pid_namespace.h>

int g0q_m4_open_once(u64 until_ns);
void g0q_m4_counts(u32 *writes, u64 *blocks);

static struct mm_struct *m4_loader_mm;
static bool m4_bound, m4_requested, m4_sealed;
static u64 m4_until_ns, m4_release_ns;
static u8 m4_released_digest[SHA256_DIGEST_SIZE];
static u32 m4_writes;
static u64 m4_blocks;

static bool m4_pid1(void)
{
	return task_pid_nr_ns(current, &init_pid_ns) == 1 && current->mm;
}

static void m4_bind_owner(void)
{
	/* Called by finit_module, after the existing synchronous worker wait.
	 * Never bind an incomplete or timed-out worker. The composite is permanent
	 * for this boot, as are its original UFS driver registrations. */
	mutex_lock(&out_lock);
	if (m4_pid1() && !frozen && !out.rc && out.step == STEP_DONE &&
	    out.ro == 1 && !out.gpt_rc && !out.block_rc && !out.part_rc &&
	    !out.sb_rc && MAJOR(out.handoff_dev) && m4_admitted_disk) {
		if (m4_phase == M4_FIRST) {
			m4_loader_mm = current->mm;
			mmgrab(m4_loader_mm);
		}
		m4_bound = true;
	}
	mutex_unlock(&out_lock);
}

static struct file *m4_claim(void)
{
	struct file *f = bdev_file_open_by_dev(out.handoff_dev, BLK_OPEN_READ | BLK_OPEN_EXCL,
					       &m4_bound, NULL);
	struct block_device *bdev;

	if (IS_ERR(f))
		return f;
	bdev = file_bdev(f);
	if (bdev->bd_disk != m4_admitted_disk || !bdev_is_partition(bdev) ||
	    bdev_partno(bdev) != G0Q_NATIVE_PARTNO ||
	    get_start_sect(bdev) != G0Q_NATIVE_START << 3 ||
	    bdev_nr_sectors(bdev) != G0Q_NATIVE_BLOCKS << 3) {
		bdev_fput(f);
		return ERR_PTR(-ESTALE);
	}
	return f;
}

static int m4_begin(u64 until_ms)
{
	struct file *claim;
	u8 digest[SHA256_DIGEST_SIZE];
	int rc;

	if (m4_phase != M4_FIRST || m4_loader_mm != current->mm ||
	    m4_requested || m4_sealed)
		return -EPERM;
	m4_requested = true;
	mmdrop(m4_loader_mm);
	m4_loader_mm = NULL;
	if (!until_ms || until_ms > 555000)
		return -EINVAL;
	m4_until_ns = until_ms * NSEC_PER_MSEC;
	claim = m4_claim();
	if (IS_ERR(claim))
		return PTR_ERR(claim);
	rc = bdev_read_only(file_bdev(claim)) ?
		m4_check_super(claim, digest, m4_until_ns) : -EROFS;
	if (!rc)
		rc = g0q_m4_open_once(m4_until_ns);
	if (!rc) {
		set_disk_ro(m4_admitted_disk, false);
		if (bdev_read_only(file_bdev(claim)))
			rc = -EROFS;
	}
	if (rc) {
		g0q_m4_close();
		set_disk_ro(m4_admitted_disk, true);
	}
	bdev_fput(claim);
	return rc;
}

static int m4_seal(void)
{
	struct file *claim;
	u8 *page;
	u64 stamp, now;
	int rc;

	if (m4_sealed || (m4_phase == M4_FIRST && !m4_requested))
		return -EPERM;
	m4_sealed = true;
	/* Ordinary unmount has returned. A final ext4 write may still be
	 * pending. Keep the original per-command deadline throughout the wait. */
	do {
		claim = m4_claim();
		if (!IS_ERR(claim) || PTR_ERR(claim) != -EBUSY || m4_phase != M4_FIRST)
			break;
		now = ktime_get_boottime_ns();
		if (now >= m4_until_ns)
			break;
		msleep(10);
	} while (true);
	stamp = ktime_get_boottime_ns();
	g0q_m4_close();
	set_disk_ro(m4_admitted_disk, true);
	if (IS_ERR(claim))
		return PTR_ERR(claim);
	rc = -ETIME;
	if (stamp >= 555ULL * NSEC_PER_SEC ||
	    (m4_phase == M4_FIRST && stamp >= m4_until_ns))
		goto out;
	rc = -EROFS;
	if (!bdev_read_only(file_bdev(claim)))
		goto out;
	page = (u8 *)__get_free_page(GFP_KERNEL);
	rc = -ENOMEM;
	if (!page)
		goto out;
	rc = g0q_read_page(claim, 0, page, 555ULL * NSEC_PER_SEC);
	if (!rc && (!g0q_super_ok(page, true) || get_unaligned_le16(page + 1024 + 0x3a) != 1))
		rc = -EUCLEAN;
	if (!rc) {
		sha256(page, G0Q_BLOCK, m4_released_digest);
		g0q_m4_counts(&m4_writes, &m4_blocks);
		if (m4_phase == M4_READBACK && (m4_writes || m4_blocks ||
		    memcmp(m4_released_digest, m4_post_digest, SHA256_DIGEST_SIZE)))
			rc = -ESTALE;
		else if (m4_phase == M4_FIRST && (!m4_writes || m4_blocks < m4_writes))
			rc = -EIO;
	}
	free_page((unsigned long)page);
out:
	bdev_fput(claim);
	if (!rc)
		m4_release_ns = stamp;
	return rc;
}

static int m4_control_set(const char *val, const struct kernel_param *kp)
{
	u64 until_ms;
	int rc;

	/* sysfs serializes parameter operations. m4_bound is also published
	 * under out_lock, after the immutable media result has been frozen. */
	if (!m4_pid1())
		return -EPERM;
	mutex_lock(&out_lock);
	if (!m4_bound)
		rc = -ENODEV;
	else if (sysfs_streq(val, "seal"))
		rc = m4_seal();
	else if (!strncmp(val, "begin:", 6) && !kstrtou64(val + 6, 10, &until_ms))
		rc = m4_begin(until_ms);
	else
		rc = -EINVAL;
	mutex_unlock(&out_lock);
	return rc;
}

static int m4_control_get(char *buf, const struct kernel_param *kp)
{
	int rc;
	mutex_lock(&out_lock);
	rc = m4_release_ns ? sysfs_emit(buf, "m4-sealed-v1 %llu %u %llu %*phN\n",
		div_u64(m4_release_ns, NSEC_PER_MSEC), m4_writes, m4_blocks,
		SHA256_DIGEST_SIZE, m4_released_digest) : -ENODATA;
	mutex_unlock(&out_lock);
	return rc;
}
static const struct kernel_param_ops m4_control_ops = {
	.set = m4_control_set,
	.get = m4_control_get,
};
module_param_cb(m4_control, &m4_control_ops, NULL, 0600);

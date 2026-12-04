/* SPDX-License-Identifier: GPL-2.0-only */
#include <linux/hex.h>
/* The RAM collector supplies this argument at finit_module after authenticating
 * the host and boot. No runtime reconfiguration or write opening is exposed. */
enum m4_media_phase { M4_UNSET, M4_FIRST, M4_READBACK };
static enum m4_media_phase m4_phase;
static u8 m4_post_digest[SHA256_DIGEST_SIZE];

static int m4_select_media(const char *arg, const struct kernel_param *kp)
{
	if (m4_phase != M4_UNSET || !arg)
		return -EINVAL;
	if (!strcmp(arg, "A")) {
		m4_phase = M4_FIRST;
		return 0;
	}
	if (strncmp(arg, "B:", 2) || strlen(arg + 2) != 2 * SHA256_DIGEST_SIZE ||
	    hex2bin(m4_post_digest, arg + 2, SHA256_DIGEST_SIZE))
		return -EINVAL;
	m4_phase = M4_READBACK;
	return 0;
}
static const struct kernel_param_ops m4_phase_ops = { .set = m4_select_media };
module_param_cb(m4_phase, &m4_phase_ops, NULL, 0);

void g0q_m4_close(void);
static int m4_admit_media_phase(void)
{
	if (m4_phase == M4_UNSET)
		return -EINVAL;
	if (m4_phase == M4_READBACK)
		g0q_m4_close();
	return 0;
}

static int m4_check_super(struct file *part, u8 digest[SHA256_DIGEST_SIZE], u64 until)
{
	const u8 *expected = m4_phase == M4_FIRST ? g0q_super_pinned : m4_post_digest;
	u8 *page;
	int rc;

	if (m4_phase == M4_UNSET)
		return -EINVAL;
	page = (void *)__get_free_page(GFP_KERNEL);
	if (!page)
		return -ENOMEM;
	rc = g0q_read_page(part, 0, page, until);
	if (!rc) {
		sha256(page, G0Q_BLOCK, digest);
		if (!g0q_super_ok(page, true) || get_unaligned_le16(page + 1024 + 0x3a) != 1)
			rc = -EUCLEAN;
		else if (memcmp(digest, expected, SHA256_DIGEST_SIZE))
			rc = -ESTALE;
	}
	free_page((unsigned long)page);
	return rc;
}

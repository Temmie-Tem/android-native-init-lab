// SPDX-License-Identifier: GPL-2.0
/* Capture actual AMC words only after rpmh_write_batch returns. No TCS or
 * register accesses. Words are the local submissions, not an AOP reply. */
static const char *const path_names[] = { "SH4", "SH0", "MC0", "ACV" };
static u32 last_amc[ARRAY_SIZE(path_names)], amc_count[ARRAY_SIZE(path_names)];
static DEFINE_SPINLOCK(amc_lock);
static bool lost_vote;

static void record_batch(struct bcm_voter *v, const struct tcs_cmd *cmd, int rc)
{
	struct qcom_icc_bcm *b;
	int i;

	spin_lock(&amc_lock);
	list_for_each_entry(b, &v->commit_list, list) {
		for (i = 0; i < ARRAY_SIZE(path_names); i++)
			if (!strcmp(b->name, path_names[i])) {
				if (rc || cmd->addr != b->addr)
					WRITE_ONCE(lost_vote, true);
				else {
					last_amc[i] = cmd->data;
					amc_count[i]++;
				}
			}
		cmd++;
	}
	spin_unlock(&amc_lock);
}

bool y2q_bcm_failed(void);
bool y2q_bcm_failed(void)
{
	return READ_ONCE(lost_vote);
}

int y2q_bcm_show(char *buf, int start);
int y2q_bcm_show(char *buf, int start)
{
	int n = start, i;
	u32 words[ARRAY_SIZE(path_names)], counts[ARRAY_SIZE(path_names)];

	spin_lock(&amc_lock);
	memcpy(words, last_amc, sizeof(words));
	memcpy(counts, amc_count, sizeof(counts));
	spin_unlock(&amc_lock);
	n += sysfs_emit_at(buf, n, "amc_error=%u", y2q_bcm_failed());
	for (i = 0; i < ARRAY_SIZE(path_names); i++)
		n += sysfs_emit_at(buf, n, " %s_xy=%u/%u n=%u", path_names[i],
			u32_get_bits(words[i], BCM_TCS_CMD_VOTE_X_MASK),
			u32_get_bits(words[i], BCM_TCS_CMD_VOTE_Y_MASK), counts[i]);
	return n - start + sysfs_emit_at(buf, n, "\n");
}

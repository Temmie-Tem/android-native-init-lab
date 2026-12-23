// SPDX-License-Identifier: GPL-2.0
#include "../drivers/interconnect/internal.h"

/* Consumer request, ICC path readback, aggregate and initial provider floor
 * are distinct. RPMh provides no frequency readback here. Only L3 reads
 * the actual EPSS selector. No device access on behalf of the status reader.
 */
static struct vote {
	u32 requested, client, aggregate, floor;
	int rc;
} votes[PATH_COUNT];
static DEFINE_SPINLOCK(vote_lock);
static bool paths_seen;
static int bw_result = -EAGAIN;
static int l3_row = -1, l3_khz = -1, l3_inherited = -1;

void y2q_l3_readback(bool initial, u32 index, int khz);
void y2q_l3_readback(bool initial, u32 index, int khz)
{
	if (initial)
		pr_info("Y2Q_BW inherited l3_row=%u l3_kHz=%d\n", index, khz);
	spin_lock(&vote_lock);
	if (initial)
		l3_inherited = index;
	l3_row = index;
	l3_khz = khz;
	spin_unlock(&vote_lock);
}

static void record_vote(int i, u32 request, int rc, bool initial)
{
	struct icc_path *p = links[i];
	struct icc_req *end = &p->reqs[p->num_nodes - 1];
	struct vote v = { request, READ_ONCE(end->peak_bw), READ_ONCE(end->node->peak_bw),
			  READ_ONCE(end->node->init_peak), rc };

	if (initial)
		pr_info("Y2Q_BW inherited sink=%d client=%u aggregate=%u floor=%u\n",
			i, v.client, v.aggregate, v.floor);
	spin_lock(&vote_lock);
	votes[i] = v;
	spin_unlock(&vote_lock);
}

static int bandwidth_show(char *buf, int start)
{
	static const char *const name[] = { "ddr", "llcc", "l3" };
	struct vote v[PATH_COUNT];
	int old, row, khz, i, n = start;

	spin_lock(&vote_lock);
	memcpy(v, votes, sizeof(v));
	old = l3_inherited;
	row = l3_row;
	khz = l3_khz;
	spin_unlock(&vote_lock);
	n += sysfs_emit_at(buf, n, "bw_paths=%d bw_rc=%d l3_inherited_row=%d l3_read_row=%d l3_read_kHz=%d\n",
		READ_ONCE(paths_seen), READ_ONCE(bw_result), old, row, khz);
	if (READ_ONCE(paths_seen))
		for (i = 0; i < PATH_COUNT; i++)
			n += sysfs_emit_at(buf, n,
				"%s request_kBps=%u icc_read_kBps=%u aggregate_kBps=%u floor_kBps=%u rc=%d\n",
				name[i], v[i].requested, v[i].client, v[i].aggregate,
				v[i].floor, v[i].rc);
	return n - start;
}

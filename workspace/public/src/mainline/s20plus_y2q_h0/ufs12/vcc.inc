// SPDX-License-Identifier: GPL-2.0-only
/* Two fixed VRM reads. Never pass through the vote cache, never read a
 * sleep/wake slot. Static storage also covers late completion. */
#include <linux/completion.h>
static struct rpmh_request y4_req[2];
static struct completion y4_done[2];
static atomic_t y4_used[2] = { ATOMIC_INIT(0), ATOMIC_INIT(0) };

static bool y4_is_read(const struct tcs_request *msg)
{
	return msg == &y4_req[0].msg || msg == &y4_req[1].msg;
}

void y4_ldoa17(struct device *dev, u32 addr, bool after);
void y4_ldoa17(struct device *dev, u32 addr, bool after)
{
	struct rpmh_request *req = &y4_req[after];
	struct rsc_drv *drv = dev_get_drvdata(dev->parent);
	int rc;

	if (!drv || !drv->tcs[ACTIVE_TCS].num_tcs ||
	    !of_machine_is_compatible("samsung,y2q") ||
	    !addr || addr != cmd_db_read_addr("ldoa17") ||
	    atomic_xchg(&y4_used[after], 1))
		return;

	init_completion(&y4_done[after]);
	req->dev = dev;
	req->completion = &y4_done[after];
	req->msg.state = RPMH_ACTIVE_ONLY_STATE;
	req->msg.cmds = req->cmd;
	req->msg.wait_for_compl = true;
	req->msg.num_cmds = 1;
	req->cmd[0].addr = addr;
	rc = rpmh_rsc_send_data(drv, &req->msg);
	if (!rc && !wait_for_completion_timeout(req->completion, msecs_to_jiffies(100)))
		rc = -ETIMEDOUT;
	pr_info("U4 ldoa17 %s rc=%d vrm_raw=%x mv=%u\n",
		after ? "enabled" : "before", rc, rc ? 0 : req->cmd[0].data,
		rc ? 0 : req->cmd[0].data & 0x1fff);
}

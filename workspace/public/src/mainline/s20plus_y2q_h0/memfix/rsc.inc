/* One fixed client, active read as in the upstream RPMh protocol. A late IRQ
 * must never see a freed request or complete a different transaction. */
#include <linux/mempath.h>
#include <linux/completion.h>
static struct rpmh_request mem_req;
static DECLARE_COMPLETION(mem_done);
static atomic_t mem_busy = ATOMIC_INIT(0);
static u32 mem_status;

int mf_read(const struct device *dev, u32 resource, u32 *data)
{
	struct rsc_drv *drv = dev_get_drvdata(dev->parent);
	int rc;

	if (!drv || mf_index(resource) < 0 || atomic_cmpxchg(&mem_busy, 0, 1))
		return -EINVAL;
	reinit_completion(&mem_done);
	mem_req.dev = dev;
	mem_req.completion = &mem_done;
	mem_req.msg.state = RPMH_ACTIVE_ONLY_STATE;
	mem_req.msg.cmds = mem_req.cmd;
	mem_req.msg.num_cmds = 1;
	mem_req.msg.wait_for_compl = true;
	mem_req.cmd[0].addr = resource;
	mem_req.cmd[0].data = 0;
	mem_status = 0;
	rc = rpmh_rsc_send_data(drv, &mem_req.msg);
	if (rc)
		return rc;
	if (!wait_for_completion_timeout(&mem_done, msecs_to_jiffies(250)))
		return -ETIMEDOUT; /* No reuse after loss of completion. */
	if ((mem_status & (CMD_STATUS_ISSUED | CMD_STATUS_COMPL)) !=
	    (CMD_STATUS_ISSUED | CMD_STATUS_COMPL))
		return -EIO;
	*data = mem_req.cmd[0].data;
	atomic_set(&mem_busy, 0);
	return 0;
}

/* Capture only the relevant, still-owned active TCS at its completion IRQ. */
static void mem_irq(struct rsc_drv *drv, int id, const struct tcs_request *req)
{
	unsigned int j;

	if (req == &mem_req.msg) {
		mem_status = read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_STATUS], id, 0);
		if (read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_ADDR], id, 0) != req->cmds[0].addr)
			mem_status = 0;
		req->cmds[0].data = read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_RESP_DATA], id, 0);
		return;
	}
	for (j = 0; j < req->num_cmds; j++) {
		const struct tcs_cmd *cmd = &req->cmds[j];
		int i = mf_index(cmd->addr);

		if (i >= 0)
			mf_complete(i, cmd->data,
				read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_DATA], id, j),
				read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_STATUS], id, j),
				req->wait_for_compl || cmd->wait,
				read_tcs_cmd(drv, drv->regs[RSC_DRV_CMD_ADDR], id, j) == cmd->addr);
	}
}

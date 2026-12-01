// SPDX-License-Identifier: GPL-2.0-only
/* Sequential samples after the exact retained UTRLRSR=1 handoff. */
struct y2q_link_report {
	const char *state, *gate;
	u32 value, task_run, hcs, intr;
};

static void y2q_sample_run(void *ctx, u32 (*read_reg)(void *, unsigned int),
			   struct y2q_link_report *r)
{
	static const struct {
		unsigned int offset;
		const char *name;
	} preceding[] = {
		{ REG_INTERRUPT_ENABLE, "IE" },
		{ REG_UTP_TRANSFER_REQ_DOOR_BELL, "UTRLDBR" },
		{ REG_UTP_TASK_REQ_DOOR_BELL, "UTMRLDBR" },
	};
	unsigned int i;

	r->state = "hce-off";
	if (read_reg(ctx, REG_CONTROLLER_ENABLE) != 1)
		return;
	r->state = "gate";
	for (i = 0; i < ARRAY_SIZE(preceding); i++) {
		r->value = read_reg(ctx, preceding[i].offset);
		if (r->value) {
			r->gate = preceding[i].name;
			return;
		}
	}
	r->value = read_reg(ctx, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (r->value != 1) {
		r->gate = "UTRLRSR";
		return;
	}
	r->task_run = read_reg(ctx, REG_UTP_TASK_REQ_LIST_RUN_STOP);
	r->hcs = read_reg(ctx, REG_CONTROLLER_STATUS);
	r->intr = read_reg(ctx, REG_INTERRUPT_STATUS);
	r->state = "sample";
}

static ssize_t y2q_format_sample(char *buf, const struct y2q_link_report *r)
{
	if (r->gate)
		return sysfs_emit(buf, "gate 0 %s %08x\n", r->gate, r->value);
	if (!strcmp(r->state, "sample"))
		return sysfs_emit(buf, "sample 0 %08x %08x %08x %08x\n",
				  r->value, r->task_run, r->hcs, r->intr);
	return sysfs_emit(buf, "%s 0\n", r->state);
}

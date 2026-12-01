// SPDX-License-Identifier: GPL-2.0-only
struct y2q_window_sample {
	u32 run, hcs, intr, ahit;
};

struct y2q_link_report {
	const char *state, *gate;
	u32 value;
	struct y2q_window_sample before, after;
};

/* The RUN read also serves as the first sample's admission check. */
static void y2q_window_status(void *ctx, u32 (*read_reg)(void *, unsigned int),
			      struct y2q_window_sample *s)
{
	s->hcs = read_reg(ctx, REG_CONTROLLER_STATUS);
	s->intr = read_reg(ctx, REG_INTERRUPT_STATUS);
	s->ahit = read_reg(ctx, REG_AUTO_HIBERNATE_IDLE_TIMER);
}

static void y2q_sample_run(void *ctx, u32 (*read_reg)(void *, unsigned int),
			   struct y2q_link_report *r)
{
	static const struct {
		unsigned int offset;
		const char *name;
	} gates[] = {
		{ REG_INTERRUPT_ENABLE, "IE" },
		{ REG_UTP_TRANSFER_REQ_DOOR_BELL, "UTRLDBR" },
		{ REG_UTP_TASK_REQ_DOOR_BELL, "UTMRLDBR" },
	};
	unsigned int i;

	r->state = "hce-off";
	if (read_reg(ctx, REG_CONTROLLER_ENABLE) != 1)
		return;
	r->state = "gate";
	for (i = 0; i < ARRAY_SIZE(gates); ++i) {
		r->value = read_reg(ctx, gates[i].offset);
		if (r->value) {
			r->gate = gates[i].name;
			return;
		}
	}
	r->before.run = read_reg(ctx, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (r->before.run != 1) {
		r->gate = "UTRLRSR";
		r->value = r->before.run;
		return;
	}
	y2q_window_status(ctx, read_reg, &r->before);
	usleep_range(100000, 101000);
	r->after.run = read_reg(ctx, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	y2q_window_status(ctx, read_reg, &r->after);
	r->state = "window";
}

static ssize_t y2q_format_sample(char *buf, const struct y2q_link_report *r)
{
	const struct y2q_window_sample *a = &r->before, *b = &r->after;

	if (r->gate)
		return sysfs_emit(buf, "gate 0 %s %08x\n", r->gate, r->value);
	if (!strcmp(r->state, "window"))
		return sysfs_emit(buf, "p 0 %08x %08x %08x %08x %08x %08x %08x %08x\n",
				  a->run, a->hcs, a->intr, a->ahit, b->run, b->hcs, b->intr, b->ahit);
	return sysfs_emit(buf, "%s 0\n", r->state);
}

// SPDX-License-Identifier: GPL-2.0-only
/* Only the local UIC mailbox and the W1C completion bit are writable. */
struct y2q_hci {
	void *ctx;
	u32 (*read)(void *, unsigned int);
	void (*write)(void *, unsigned int, u32);
	void (*pause)(void);
};

static const u32 y2q_get_args[] = {
	0x00410000, /* TX lane 0 FSM, first query */
	0x15710000, /* PA_PWRMODE */
	0x15680000, 0x15830000, /* PA_TXGEAR, PA_RXGEAR */
	0x15600000, 0x15800000, /* PA_ACTIVETXDATALANES, PA_ACTIVERXDATALANES */
	0x00410000, /* TX lane 0 FSM, last query */
};

struct y2q_link_report {
	const char *state;
	u32 issued, initial_is, last_is, code;
	u32 values[ARRAY_SIZE(y2q_get_args)];
	bool sampled;
};

static bool y2q_get_ready(struct y2q_hci *io)
{
	void *c = io->ctx;

	return io->read(c, REG_CONTROLLER_ENABLE) == 1 &&
	       !io->read(c, REG_INTERRUPT_ENABLE) &&
	       !io->read(c, REG_UTP_TRANSFER_REQ_DOOR_BELL) &&
	       !io->read(c, REG_UTP_TASK_REQ_DOOR_BELL) &&
	       io->read(c, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) == 1 &&
	       !io->read(c, REG_UTP_TASK_REQ_LIST_RUN_STOP) &&
	       io->read(c, REG_CONTROLLER_STATUS) == 0x10f &&
	       !io->read(c, REG_AUTO_HIBERNATE_IDLE_TIMER);
}

static void y2q_link_once(struct y2q_hci *io, struct y2q_link_report *r)
{
	unsigned int i, poll;
	void *c = io->ctx;

	r->state = "guard";
	if (!y2q_get_ready(io))
		return;
	r->initial_is = io->read(c, REG_INTERRUPT_STATUS);
	r->sampled = true;
	r->last_is = r->initial_is;
	for (i = 0; i < ARRAY_SIZE(y2q_get_args); i++) {
		r->state = "guard";
		if (!y2q_get_ready(io))
			return;
		r->state = "baseline";
		if (r->last_is & ~UIC_COMMAND_COMPL)
			return;
		r->last_is = io->read(c, REG_INTERRUPT_STATUS);
		if (r->last_is == UIC_COMMAND_COMPL)
			io->write(c, REG_INTERRUPT_STATUS, UIC_COMMAND_COMPL);
		else if (r->last_is)
			return;
		r->last_is = io->read(c, REG_INTERRUPT_STATUS);
		if (r->last_is)
			return;

		io->write(c, REG_UIC_COMMAND_ARG_1, y2q_get_args[i]);
		io->write(c, REG_UIC_COMMAND_ARG_2, 0);
		io->write(c, REG_UIC_COMMAND_ARG_3, 0);
		r->state = "guard";
		if (!y2q_get_ready(io))
			return;
		r->state = "baseline";
		r->last_is = io->read(c, REG_INTERRUPT_STATUS);
		if (r->last_is)
			return;
		r->issued++;
		io->write(c, REG_UIC_COMMAND, UIC_CMD_DME_GET);
		r->state = "completion";
		for (poll = 0; ; poll++) {
			r->last_is = io->read(c, REG_INTERRUPT_STATUS);
			if (r->last_is || poll == 10)
				break;
			io->pause();
		}
		if (r->last_is != UIC_COMMAND_COMPL)
			return;
		r->state = "result";
		r->code = io->read(c, REG_UIC_COMMAND_ARG_2) & 0xff;
		if (r->code)
			return;
		r->values[i] = io->read(c, REG_UIC_COMMAND_ARG_3);
		r->state = "guard";
		if (!y2q_get_ready(io))
			return;
		r->state = "completion";
		r->last_is = io->read(c, REG_INTERRUPT_STATUS);
		if (r->last_is != UIC_COMMAND_COMPL)
			return;
	}
	r->state = "m7";
}

static ssize_t y2q_get_format(char *buf, const struct y2q_link_report *r)
{
	const u32 *v = r->values;

	if (!strcmp(r->state, "m7"))
		return sysfs_emit(buf, "m7 %08x %08x %08x %08x %08x %08x %08x %08x\n",
				  r->initial_is, v[0], v[1], v[2], v[3], v[4], v[5], v[6]);
	if (!r->sampled)
		return sysfs_emit(buf, "%s 0\n", r->state);
	return sysfs_emit(buf, "stop %s %u %08x %08x %02x\n", r->state, r->issued,
			  r->initial_is, r->last_is, r->code);
}

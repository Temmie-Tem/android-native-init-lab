// SPDX-License-Identifier: GPL-2.0-only
/* Register names and masks come from the selected kernel's <ufs/ufshci.h>. */
struct y2q_hci {
	void *ctx;
	u32 (*read)(void *ctx, unsigned int reg);
	void (*write)(void *ctx, unsigned int reg, u32 value);
	void (*pause)(void);
};

struct y2q_link_report {
	const char *state;
	u32 sent, before, interrupt, code, after;
};

static void y2q_link_once(struct y2q_hci *io, struct y2q_link_report *r)
{
	unsigned int i;
	void *ctx = io->ctx;

	r->state = "hce-off";
	if (io->read(ctx, REG_CONTROLLER_ENABLE) != 1)
		return;
	r->state = "busy";
	if (io->read(ctx, REG_INTERRUPT_ENABLE) ||
	    io->read(ctx, REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
	    io->read(ctx, REG_UTP_TASK_REQ_DOOR_BELL) ||
	    io->read(ctx, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
	    io->read(ctx, REG_UTP_TASK_REQ_LIST_RUN_STOP))
		return;
	r->before = io->read(ctx, REG_CONTROLLER_STATUS);
	if (r->before & (HOST_ERROR_INDICATOR | DEVICE_ERROR_INDICATOR)) {
		r->state = "hcs-error";
		return;
	}
	if (r->before & DEVICE_PRESENT) {
		r->state = "present";
		return;
	}
	if (!(r->before & UIC_COMMAND_READY)) {
		r->state = "not-ready";
		return;
	}
	r->interrupt = io->read(ctx, REG_INTERRUPT_STATUS);
	if (r->interrupt) {
		r->state = "stale";
		return;
	}

	io->write(ctx, REG_UIC_COMMAND_ARG_1, 0);
	io->write(ctx, REG_UIC_COMMAND_ARG_2, 0);
	io->write(ctx, REG_UIC_COMMAND_ARG_3, 0);
	r->sent = 1;
	io->write(ctx, REG_UIC_COMMAND, UIC_CMD_DME_LINK_STARTUP);
	r->state = "timeout";
	for (i = 0; i < 500; ++i) {
		u32 sample = io->read(ctx, REG_INTERRUPT_STATUS);
		/* A transient UIC_ERROR may precede completion; keep its evidence. */
		r->interrupt |= sample;
		if (sample & ~(UIC_COMMAND_COMPL | UIC_LINK_STARTUP | UIC_ERROR)) {
			r->state = "error";
			return;
		}
		if (sample & UIC_COMMAND_COMPL) {
			r->code = io->read(ctx, REG_UIC_COMMAND_ARG_2) & 0xff;
			r->after = io->read(ctx, REG_CONTROLLER_STATUS);
			if (r->after & (HOST_ERROR_INDICATOR | DEVICE_ERROR_INDICATOR))
				r->state = "hcs-after";
			else if (r->code)
				r->state = "result";
			else if (!(r->after & DEVICE_PRESENT))
				r->state = "no-device";
			else
				r->state = (r->interrupt & UIC_ERROR) ? "linked-with-uic-error" : "linked";
			return;
		}
		io->pause();
	}
}

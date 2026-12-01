// SPDX-License-Identifier: GPL-2.0-only
/* Host model only. All accesses below target the virtual bank in this file. */
enum { MIB_COUNT = 7 };
static const u32 mib_selectors[MIB_COUNT] = {
	0x00410000, 0x15710000, 0x15680000, 0x15830000,
	0x15600000, 0x15800000, 0x00410000,
};
struct mib_bank {
	u32 words[0xa0 / 4], values[MIB_COUNT];
	unsigned int issued, fault;
};

static void mib_write(struct mib_bank *b, unsigned int offset, u32 value)
{
	u32 *w = b->words;

	pr_info("Y2Q_MIB_WRITE %02x %08x\n", offset, value);
	switch (offset) {
	case REG_INTERRUPT_STATUS:
		if (value != UIC_COMMAND_COMPL)
			panic("invalid virtual W1C");
		if (b->fault != 1)
			w[offset / 4] &= ~value;
		break;
	case REG_UIC_COMMAND_ARG_1:
	case REG_UIC_COMMAND_ARG_2:
	case REG_UIC_COMMAND_ARG_3:
		w[offset / 4] = value;
		break;
	case REG_UIC_COMMAND:
		if (value != 1 || b->issued >= MIB_COUNT ||
		    w[REG_UIC_COMMAND_ARG_1 / 4] != mib_selectors[b->issued] ||
		    w[REG_UIC_COMMAND_ARG_2 / 4] || w[REG_UIC_COMMAND_ARG_3 / 4])
			panic("unexpected virtual UIC command");
		w[REG_UIC_COMMAND_ARG_3 / 4] = b->values[b->issued++];
		if (b->fault == 2)
			break;
		w[REG_INTERRUPT_STATUS / 4] |= UIC_COMMAND_COMPL;
		if (b->fault == 3)
			w[REG_UIC_COMMAND_ARG_2 / 4] = 1;
		if (b->fault == 4)
			w[REG_INTERRUPT_STATUS / 4] |= UIC_ERROR;
		if (b->fault == 5)
			w[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = 0; /* external change */
		break;
	default:
		panic("write outside virtual mailbox");
	}
}

static bool mib_admitted(const struct mib_bank *b)
{
	const u32 *w = b->words;

	return w[REG_CONTROLLER_ENABLE / 4] == 1 && !w[REG_INTERRUPT_ENABLE / 4] &&
		!w[REG_UTP_TRANSFER_REQ_DOOR_BELL / 4] && !w[REG_UTP_TASK_REQ_DOOR_BELL / 4] &&
		w[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] == 1 &&
		!w[REG_UTP_TASK_REQ_LIST_RUN_STOP / 4] &&
		w[REG_CONTROLLER_STATUS / 4] == 0x10f &&
		!w[REG_AUTO_HIBERNATE_IDLE_TIMER / 4];
}

/* A zero completion baseline, followed by a new completion and result 0,
 * is required for every value. Stop on uncertainty; no command is retried. */
static const char *mib_try(struct mib_bank *b, u32 *values)
{
	u32 *w = b->words;
	unsigned int i, poll;

	for (i = 0; i < MIB_COUNT; i++) {
		if (!mib_admitted(b))
			return "guard";
		if (w[REG_INTERRUPT_STATUS / 4] == UIC_COMMAND_COMPL)
			mib_write(b, REG_INTERRUPT_STATUS, UIC_COMMAND_COMPL);
		if (w[REG_INTERRUPT_STATUS / 4])
			return "baseline";
		mib_write(b, REG_UIC_COMMAND_ARG_1, mib_selectors[i]);
		mib_write(b, REG_UIC_COMMAND_ARG_2, 0);
		mib_write(b, REG_UIC_COMMAND_ARG_3, 0);
		mib_write(b, REG_UIC_COMMAND, 1); /* local DME_GET */
		for (poll = 0; poll < 10 && !READ_ONCE(w[REG_INTERRUPT_STATUS / 4]); poll++)
			usleep_range(1000, 1500);
		if (w[REG_INTERRUPT_STATUS / 4] != UIC_COMMAND_COMPL)
			return "completion";
		if ((w[REG_UIC_COMMAND_ARG_2 / 4] & 0xff) || !mib_admitted(b))
			return "result";
		values[i] = w[REG_UIC_COMMAND_ARG_3 / 4];
	}
	return "ok";
}

static char mib_line[80];
/* This mode reads only the two scripted epochs. No mailbox or interrupt ACK. */
static void mib_capture(const struct mib_bank *b, u32 *sample)
{
	sample[0] = READ_ONCE(b->words[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4]);
	sample[1] = READ_ONCE(b->words[REG_CONTROLLER_STATUS / 4]);
	sample[2] = READ_ONCE(b->words[REG_INTERRUPT_STATUS / 4]);
	sample[3] = READ_ONCE(b->words[REG_AUTO_HIBERNATE_IDLE_TIMER / 4]);
}

static void mib_passive_window(struct mib_bank *b, const u32 *next)
{
	u32 a[4], z[4];

	mib_capture(b, a);
	msleep(100);
	/* Supply the next epoch of the simulated hardware, outside the observer. */
	b->words[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = next[0];
	b->words[REG_CONTROLLER_STATUS / 4] = next[1];
	b->words[REG_INTERRUPT_STATUS / 4] = next[2];
	b->words[REG_AUTO_HIBERNATE_IDLE_TIMER / 4] = next[3];
	mib_capture(b, z);
	scnprintf(mib_line, sizeof(mib_line), "p 0 %08x %08x %08x %08x %08x %08x %08x %08x\n",
		  a[0], a[1], a[2], a[3], z[0], z[1], z[2], z[3]);
}

static void y2q_vm_attempt(void)
{
	struct mib_bank bank = {};
	u32 input[MIB_COUNT + 3], values[MIB_COUNT], next[4];
	const char *status;

	if (of_property_read_u32_array(of_root, "lab,y2q-mib", input, ARRAY_SIZE(input)))
		return;
	memcpy(bank.values, input, sizeof(bank.values));
	bank.fault = input[MIB_COUNT];
	bank.words[REG_AUTO_HIBERNATE_IDLE_TIMER / 4] = input[MIB_COUNT + 1];
	bank.words[REG_INTERRUPT_STATUS / 4] = input[MIB_COUNT + 2];
	bank.words[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = 1;
	bank.words[REG_CONTROLLER_ENABLE / 4] = 1;
	bank.words[REG_CONTROLLER_STATUS / 4] = 0x10f;
	if (!of_property_read_u32_array(of_root, "lab,y2q-passive-window", next, ARRAY_SIZE(next))) {
		mib_passive_window(&bank, next);
		return;
	}
	status = mib_try(&bank, values);
	if (strcmp(status, "ok"))
		scnprintf(mib_line, sizeof(mib_line), "skip %s %u\n", status, bank.issued);
	else
		scnprintf(mib_line, sizeof(mib_line), "mib 7 %08x %08x %08x %08x %08x %08x %08x\n",
			  values[0], values[1], values[2], values[3], values[4], values[5], values[6]);
}

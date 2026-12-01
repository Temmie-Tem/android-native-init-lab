// SPDX-License-Identifier: GPL-2.0-only
/* Virtual inputs only. No PCI storage functions or media backend are required. */
struct y2q_vm_samples {
	u32 cells[8];
	unsigned int pos;
};

static u32 y2q_vm_sample_read(void *ctx, unsigned int reg)
{
	static const unsigned int offsets[] = {
		REG_CONTROLLER_ENABLE, REG_INTERRUPT_ENABLE, REG_UTP_TRANSFER_REQ_DOOR_BELL,
		REG_UTP_TASK_REQ_DOOR_BELL, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP,
		REG_UTP_TASK_REQ_LIST_RUN_STOP, REG_CONTROLLER_STATUS, REG_INTERRUPT_STATUS
	};
	struct y2q_vm_samples *s = ctx;

	if (s->pos >= ARRAY_SIZE(offsets) || reg != offsets[s->pos])
		panic("unexpected virtual UFSHCI read");
	pr_info("Y2Q_SAMPLE_READ %02x\n", reg);
	return s->cells[s->pos++];
}

static void y2q_vm_attempt(void)
{
	struct y2q_vm_samples samples = {};

	y2q_report.state = "no-controller";
	if (!of_property_read_u32_array(of_root, "lab,y2q-run-samples", samples.cells,
					 ARRAY_SIZE(samples.cells)))
		y2q_sample_run(&samples, y2q_vm_sample_read, &y2q_report);
}

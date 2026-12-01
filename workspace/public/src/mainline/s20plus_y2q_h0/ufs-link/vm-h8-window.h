// SPDX-License-Identifier: GPL-2.0-only
/* Virtual read callback only; both samples and the delay use production code. */
struct y2q_vm_window {
	u32 cells[12];
	unsigned int pos;
	u64 first_end_ns;
};

static u32 y2q_vm_window_read(void *ctx, unsigned int reg)
{
	static const unsigned int offsets[] = {
		0x34, 0x24, 0x58, 0x78,
		0x60, 0x30, 0x20, 0x18,
		0x60, 0x30, 0x20, 0x18,
	};
	struct y2q_vm_window *w = ctx;
	u32 value;

	if (w->pos >= ARRAY_SIZE(offsets) || offsets[w->pos] != reg)
		panic("unexpected virtual window read");
	if (w->pos == 8)
		pr_info("Y2Q_WINDOW_GAP_NS %llu\n", ktime_get_ns() - w->first_end_ns);
	pr_info("Y2Q_SAMPLE_READ %02x\n", reg);
	value = w->cells[w->pos++];
	if (w->pos == 8)
		w->first_end_ns = ktime_get_ns();
	return value;
}

static void y2q_vm_attempt(void)
{
	struct y2q_vm_window w = {};

	y2q_report.state = "no-controller";
	if (!of_property_read_u32_array(of_root, "lab,y2q-run-samples", w.cells, ARRAY_SIZE(w.cells)))
		y2q_sample_run(&w, y2q_vm_window_read, &y2q_report);
}

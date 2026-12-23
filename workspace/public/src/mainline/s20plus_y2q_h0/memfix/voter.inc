/* In bcm-voter.c. Only the four apps-memory BCMs are held. This does not
 * invalidate other clients' ICC requests or force global sync_state. */
#include <linux/mempath.h>
#include <soc/qcom/cmd-db.h>

static const char *const mem_names[] = { "SH4", "SH0", "MC0", "ACV" };
static const int release_at[] = { 1, 2, 3, 3 };
static struct qcom_icc_bcm *mem_bcm[MF_NUM];
static struct device *mem_dev;
static int phase;
static bool mem_error;
static atomic_t completions[MF_NUM];
static int start_count[MF_NUM];

static int mem_id(const char *name)
{
	int i;

	for (i = 0; i < MF_NUM; i++)
		if (!strcmp(mem_names[i], name))
			return i;
	return -1;
}

int mf_index(u32 resource)
{
	int i;

	for (i = 0; i < MF_NUM; i++) {
		struct qcom_icc_bcm *b = smp_load_acquire(&mem_bcm[i]);

		if (b && resource == b->addr)
			return i;
	}
	return -1;
}

static bool mem_hold(struct bcm_voter *voter, struct qcom_icc_bcm *b)
{
	int i = mem_id(b->name);

	if (i < 0)
		return false;
	if (!mem_bcm[i]) {
		mem_dev = voter->dev;
		smp_store_release(&mem_bcm[i], b);
		pr_info("Y2Q_MEM hold %s unit=%u width=%u vcd=%u\n",
			b->name, b->aux_data.unit, b->aux_data.width, b->aux_data.vcd);
	}
	if (b != mem_bcm[i] || voter->dev != mem_dev)
		WRITE_ONCE(mem_error, true);
	return READ_ONCE(phase) < release_at[i] || READ_ONCE(mem_error);
}

/* Print the exact command after VCD sorting, along with all bucket values.
 * Equal wake/sleep pairs are normally elided by the voter. */
static void mem_command(struct qcom_icc_bcm *b, int bucket, const struct tcs_cmd *cmd)
{
	if (mem_id(b->name) < 0 || READ_ONCE(phase) > 4)
		return;
	pr_info("Y2Q_MEM cmd %s bucket=%d data=%08x wait=%u AMC=%llu/%llu WAKE=%llu/%llu SLEEP=%llu/%llu\n",
		b->name, bucket, cmd->data, cmd->wait, b->vote_x[0], b->vote_y[0],
		b->vote_x[1], b->vote_y[1], b->vote_x[2], b->vote_y[2]);
}

void mf_complete(int i, u32 sent, u32 echo, u32 status, bool wait, bool same)
{
	bool ok = same && sent == echo && (status & BIT(8)) && (!wait || status & BIT(16));

	if (READ_ONCE(phase) <= 4 || !ok)
		pr_info("Y2Q_MEM irq %s sent=%08x echo=%08x status=%08x wait=%d matched=%d\n",
			mem_names[i], sent, echo, status, wait, ok);
	if (!ok)
		WRITE_ONCE(mem_error, true);
	atomic_inc(&completions[i]);
}

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
/* Synthetic widths and units. Exercise the shipped encoder and IRQ checks. */
static u32 simulated[MF_NUM];
void mf_simulate(bool dram, u32 peak)
{
	int i;

	for (i = 0; i < MF_NUM; i++) {
		struct tcs_cmd cmd;
		u32 y, echo;

		if (phase < release_at[i] || (i >= MF_MC0 && !dram))
			continue;
		y = i == MF_ACV ? 8 : max(1U, peak / 1000);
		tcs_cmd_gen(&cmd, 0, y, 0, true, true);
		echo = cmd.data;
		if (of_property_read_bool(of_root, "lab,mem-echo") && i == MF_SH0)
			echo ^= 1;
		simulated[i] = echo;
		mf_complete(i, cmd.data, echo, BIT(8) | BIT(16), true, true);
	}
}
#endif

int mf_sample(void)
{
	int i;

	for (i = 0; i < MF_NUM; i++) {
		u32 data;
#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
		if (of_property_read_bool(of_root, "lab,mem-read"))
			return -ETIMEDOUT;
		data = simulated[i];
#else
		int rc = mf_read(mem_dev, mem_bcm[i]->addr, &data);

		if (rc) {
			pr_warn("Y2Q_MEM read %s failed rc=%d\n", mem_names[i], rc);
			WRITE_ONCE(mem_error, true);
			return rc;
		}
#endif
		pr_info("Y2Q_MEM read stage=%d %s raw=%08x x=%u y=%u\n",
			phase, mem_names[i], data, (data >> 14) & 16383, data & 16383);
	}
	return 0;
}

int mf_begin(void)
{
#if !IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	int i;

	for (i = 0; i < MF_NUM; i++) {
		struct qcom_icc_bcm *b = smp_load_acquire(&mem_bcm[i]);
		struct qcom_icc_node *n;
		struct tcs_cmd cmd;
		size_t len;
		u64 x, y;

		if (!b || !mem_dev || !b->addr || b->num_nodes != 1 ||
		    cmd_db_read_slave_id(b->name) != CMD_DB_HW_BCM ||
		    IS_ERR_OR_NULL(cmd_db_read_aux_data(b->name, &len)) ||
		    len != sizeof(struct bcm_db) || mf_index(b->addr) != i ||
		    (i == MF_ACV ? b->enable_mask != 8 :
		     (!b->aux_data.width || !b->aux_data.unit || b->enable_mask)))
			return -EINVAL;
		n = b->nodes[0];
		/* Counterfactual long-off calculation, never submitted here. */
		if (i == MF_ACV) {
			x = 0;
			y = 8;
		} else {
			u64 v = (u64)INT_MAX * b->aux_data.width;

			x = bcm_div(bcm_div(v, n->buswidth * n->channels) * b->vote_scale, b->aux_data.unit);
			y = bcm_div(bcm_div(v, n->buswidth) * b->vote_scale, b->aux_data.unit);
		}
		tcs_cmd_gen(&cmd, x, y, 0, true, true);
		pr_info("Y2Q_MEM old-floor %s all_buckets=%llu/%llu commit_word=%08x\n",
			b->name, x, y, cmd.data);
	}
#endif
	return READ_ONCE(mem_error) ? -EIO : mf_sample();
}

int mf_stage(unsigned int stage)
{
	int i;

	if (stage != phase + 1 || READ_ONCE(mem_error))
		return -EIO;
	for (i = 0; i < MF_NUM; i++)
		start_count[i] = atomic_read(&completions[i]);
	WRITE_ONCE(phase, stage);
	return 0;
}

int mf_check(unsigned int stage)
{
	int i;

	for (i = 0; i < MF_NUM; i++)
		if (stage == release_at[i] && start_count[i] == atomic_read(&completions[i]))
			return -ENODATA;
	return READ_ONCE(mem_error) ? -EIO : mf_sample();
}

void mf_release(void)
{
	WRITE_ONCE(phase, 5);
}

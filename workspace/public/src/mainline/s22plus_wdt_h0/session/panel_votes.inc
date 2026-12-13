// SPDX-License-Identifier: GPL-2.0-only
/* Included in the fixed session module, once after synchronous probe returns.
 * The original PANELOFF3 record describes the end of DCS, before this step.
 * No register reads, unbind, shared-domain operation or firmware call here. */
struct panel_sample {
	int usage, active, suspended;
	unsigned int vote, saved;
};

static struct {
	struct panel_sample before, after;
	int stage, icc_rc, pm_rc;
} release_result;

static struct panel_sample panel_sample(struct device *dev)
{
	struct generic_pm_domain_data *pd = dev_gpd_data(dev);

	return (struct panel_sample) {
		.usage = atomic_read(&dev->power.usage_count),
		.active = pm_runtime_active(dev),
		.suspended = pm_runtime_suspended(dev),
		.vote = READ_ONCE(pd->performance_state),
		.saved = READ_ONCE(pd->rpm_pstate),
	};
}

static bool panel_nominal(struct panel_sample s)
{
	return s.usage == 1 && s.active && !s.suspended && s.vote == 256 && !s.saved;
}

/* Only off_init can reach this. No workqueue, parameter setter or retry. */
static void panel_release(void)
{
	struct device *dev;
	unsigned int i;
	u32 flags = ctx.words[W_FLAGS];
	const u32 need = G0Q_F_DRAINED | G0Q_F_RESTORED |
		G0Q_F_REGIONS_RELEASED | G0Q_F_LEASE_KEPT;

	if (release_result.stage || !priv.pdev || !priv.cfg ||
	    ctx.outcome != G0Q_DONE || ctx.stage != G0Q_ST_RESTORED ||
	    ctx.rc || ctx.stopped || ctx.sent != 4 || ctx.hw_done != 4 ||
	    ctx.attempt.packets_started != 4 || ctx.attempt.packets_completed != 4 ||
	    !test_bit(W_ICC_RC, ctx.valid) || ctx.words[W_ICC_RC] ||
	    (flags & need) != need || (flags & (G0Q_F_REGIONS_HELD | G0Q_F_MMIO_STOPPED)) ||
	    priv.bank_locked || priv.gcc_locked || priv.dispcc_claimed ||
	    priv.hf_axi || priv.gcc_map || priv.bank || priv.gcc)
		return;
	for (i = 0; i < ARRAY_SIZE(priv.win); i++)
		if (priv.win[i].base)
			return;

	dev = &priv.pdev->dev;
	if (!device_trylock(dev))
		return;
	if (!dev->driver || !dev->pm_domain || !dev->power.subsys_data ||
	    !dev->power.subsys_data->domain_data || !pm_runtime_enabled(dev))
		goto out;
	release_result.before = panel_sample(dev);
	release_result.stage = 1;
	if (!panel_nominal(release_result.before) || !PANEL_LEVEL)
		goto sample;
	/* Drop just the 74000 kB/s cpu-cfg peak. Keep the zero-bandwidth
	 * handle as icc_put would issue another, unchecked set_bw. */
	release_result.stage = 2;
	release_result.icc_rc = icc_set_bw(priv.cfg, 0, 0);
	if (release_result.icc_rc || PANEL_LEVEL != 2 || !panel_nominal(panel_sample(dev)))
		goto sample;
	/* Exactly one matching put, even on error the count stays decremented.
	 * Let genpd aggregate peers and parents. Never force the shared rail. */
	release_result.stage = 3;
	release_result.pm_rc = pm_runtime_put_sync_suspend(dev);
sample:
	release_result.after = panel_sample(dev);
out:
	device_unlock(dev);
}

static int panel_format(char *buf, int n)
{
	struct panel_sample a = release_result.before, b = release_result.after;

	if (n <= 0 || buf[n - 1] != '\n')
		return -EINVAL;
	return n - 1 + sysfs_emit_at(buf, n - 1,
		" PP1 %u %d %d %d %d %d %d %u %u %d %d %d %u %u\n",
		(unsigned int)PANEL_LEVEL, release_result.stage,
		release_result.icc_rc, release_result.pm_rc,
		a.usage, a.active, a.suspended, a.vote, a.saved,
		b.usage, b.active, b.suspended, b.vote, b.saved);
}

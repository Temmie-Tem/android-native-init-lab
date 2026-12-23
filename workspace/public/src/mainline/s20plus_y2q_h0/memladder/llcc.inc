/* Called only by the SM8250 LLCC driver. No driver registration until the
 * timed independent comparison. Never reset or deactivate a live slice. */
static atomic_t started_cpuss = ATOMIC_INIT(0);
static int cpuss_result = -ENODEV;

static int banks_match(bool after)
{
	unsigned int i, status, a0, a1;
	int ret = 0;

	for (i = 0; i < 4; i++) {
		struct regmap *map = drv_data->regmaps[i];

		if (regmap_read(map, LLCC_TRP_STATUSn(1), &status) ||
		    regmap_read(map, LLCC_TRP_ATTR0_CFGn(1), &a0) ||
		    regmap_read(map, LLCC_TRP_ATTR1_CFGn(1), &a1))
			return -EIO;
		pr_info("Y2Q_CPUSS %s bank=%u status=%x attr0=%08x attr1=%08x\n",
			after ? "after" : "before", i, status, a0, a1);
		if (after ? ((status & 3) != ACTIVATE || a0 != 0x0fff0000 || a1 != 0x30000018)
			  : (status != DEACTIVATE || a0 || a1))
			ret = -EINVAL;
	}
	return ret;
}

static int program_cpuss(struct platform_device *pdev, const struct qcom_llcc_config *cfg)
{
	static const u32 shared[] = { LLCC_TRP_SCID_DIS_CAP_ALLOC, LLCC_TRP_PCB_ACT,
		LLCC_TRP_WRSC_EN, LLCC_TRP_WRSC_CACHEABLE_EN };
	unsigned int count = drv_data->version >= LLCC_VERSION_2_1_0_0 ? 4 : 3;
	unsigned int i, j, val, bcast;
	int rc;

	if (atomic_cmpxchg(&started_cpuss, 0, 1) || cfg != sm8250_cfg ||
	    drv_data->num_banks != 4 || drv_data->version >> 24 != 2 ||
	    drv_data->cfg != sm8250_data || drv_data->cfg_size != 1 ||
	    sm8250_data[0].slice_id != 1 || sm8250_data[0].usecase_id != LLCC_CPUSS)
		return -EINVAL;

	/* A broadcast read-modify-write must preserve every other slice. */
	for (i = 0; i < count; i++) {
		if (regmap_read(drv_data->bcast_regmap, shared[i], &bcast))
			return -EIO;
		for (j = 0; j < 4; j++)
			if (regmap_read(drv_data->regmaps[j], shared[i], &val) || val != bcast)
				return -EINVAL;
	}
	rc = banks_match(false);
	if (rc)
		return rc;
	pr_info("Y2Q_CPUSS upstream activate\n");
	rc = qcom_llcc_cfg_program(pdev, cfg);
	if (rc)
		return rc;
	return banks_match(true);
}

#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
/* Regmap fixture running the same v2 code, including the trigger and poll. */
static struct {
	u32 attr0, attr1, pcb, status, writes;
} sim = { .status = DEACTIVATE };

static int y2q_llcc_read(void *ctx, unsigned int reg, unsigned int *v)
{
	switch (reg) {
	case LLCC_TRP_ATTR0_CFGn(1): *v = sim.attr0; break;
	case LLCC_TRP_ATTR1_CFGn(1): *v = sim.attr1; break;
	case LLCC_TRP_STATUSn(1): *v = sim.status; break;
	case LLCC_TRP_PCB_ACT: *v = sim.pcb; break;
	case LLCC_TRP_SCID_DIS_CAP_ALLOC:
	case LLCC_TRP_WRSC_EN: *v = 0; break;
	default: return -EIO;
	}
	return 0;
}

static int y2q_llcc_write(void *ctx, unsigned int reg, unsigned int v)
{
	static const u32 expected[][2] = {
		{ LLCC_TRP_ATTR1_CFGn(1), 0x30000018 },
		{ LLCC_TRP_ATTR0_CFGn(1), 0x0fff0000 },
		{ LLCC_TRP_PCB_ACT, 2 },
		{ LLCC_TRP_ACT_CTRLn(1), 3 },
		{ LLCC_TRP_ACT_CTRLn(1), 2 },
	};
	if (sim.writes >= ARRAY_SIZE(expected) ||
	    reg != expected[sim.writes][0] || v != expected[sim.writes][1]) {
		pr_err("H0_ERROR unexpected LLCC write\n");
		return -EIO;
	}
	sim.writes++;
	switch (reg) {
	case LLCC_TRP_ATTR0_CFGn(1): sim.attr0 = v; break;
	case LLCC_TRP_ATTR1_CFGn(1): sim.attr1 = v; break;
	case LLCC_TRP_PCB_ACT: sim.pcb = v; break;
	case LLCC_TRP_ACT_CTRLn(1):
		if (v == 2 && !of_property_read_bool(of_root, "lab,llcc-timeout")) {
			sim.status = ACTIVATE;
			if (of_property_read_bool(of_root, "lab,llcc-drift"))
				sim.attr0 ^= 1;
		}
		break;
	}
	return 0;
}

int ladder_llcc(void)
{
	static struct llcc_drv_data dummy;
	static struct regmap *maps[4];
	static unsigned long bits;
	static const struct regmap_config config = {
		.reg_bits = 32, .val_bits = 32, .reg_stride = 4,
		.reg_read = y2q_llcc_read, .reg_write = y2q_llcc_write,
	};
	int i, rc;

	if (of_property_read_bool(of_root, "lab,llcc-stuck"))
		msleep(600000);
	if (of_property_read_bool(of_root, "lab,llcc-live"))
		sim.status = ACTIVATE;
	maps[0] = regmap_init(NULL, NULL, NULL, &config);
	if (IS_ERR(maps[0]))
		return -ENOMEM;
	for (i = 1; i < 4; i++)
		maps[i] = maps[0];
	dummy.version = LLCC_VERSION_2_0_0_0;
	dummy.num_banks = 4;
	dummy.bitmap = &bits;
	dummy.regmaps = maps;
	dummy.bcast_regmap = maps[0];
	dummy.cfg = sm8250_data;
	dummy.cfg_size = 1;
	mutex_init(&dummy.lock);
	drv_data = &dummy;
	rc = program_cpuss(NULL, sm8250_cfg);
	pr_info("Y2Q_CPUSS model writes=%u rc=%d\n", sim.writes, rc);
	return rc;
}
#endif

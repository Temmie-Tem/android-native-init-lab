// SPDX-License-Identifier: GPL-2.0-only
/* QEMU virt only. The real adapter algorithm is compiled from the patched
 * 7.3.11 source. The substitute below is the transport *after* the guard. */
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>

static int geni_i2c_xfer(struct i2c_adapter *, struct i2c_msg *, int);
#include "geni_entry.inc"

static struct i2c_adapter bus = {
	.owner = THIS_MODULE,
	.algo = &geni_i2c_algo,
	.name = "G0Q-RAM",
	.dev.groups = g0q_groups,
};

static const struct { u8 id, rev, bc, cc0; } history[] = {
#include "replay.inc"
};
static const struct { u8 ok, input, detail, mode, prot, select; } charge[] = {
#include "charge.inc"
};
static const struct { u8 bc, cc0, cc1, pd0, pd1; } port[] = {
#include "port.inc"
};
static struct g0q_sample chip;
static u8 detail, prot;
static unsigned int wire, malformed, tested, step, flip, injections;
static u8 next_mode;
static int inject_at, inject_rc;
static u8 dc_id;
static u8 *caller_reg;

/* Each case must still be evaluated if a valid diagnostic field changes. */
#define EXPECT(name, expression, limit) do { \
	long measured = (expression), expected = (limit); \
	if (measured != expected) { \
		pr_err("G0Q_FAIL check=%s measured=%ld limit=%ld step=%u\n", \
		       name, measured, expected, step); \
		return -EINVAL; \
	} \
	tested++; \
} while (0)

static void reset_sample(void)
{
	chip = (struct g0q_sample) {
		.id = G0Q_ID, .rev = MAX77705_PASS2, .bc = BIT(7),
		.cc0 = BIT(6) | 1, .pd0 = 1, .pd1 = BIT(7) | BIT(4),
		.mode = 5, .ok = BIT(6), .input = 3 << 5, .select = BIT(5),
		.direct = BIT(6), .ctrl = BIT(7),
	};
	dc_id = DC_EXPECT;
	flip = 0;
	next_mode = 15;
	inject_at = 0;
}

static int geni_i2c_xfer(struct i2c_adapter *a, struct i2c_msg *m, int n)
{
	u8 reg, val;
	u16 target;

	wire++;
	if (a != &bus || n != 2 || m[0].len != 1 || m[0].flags ||
	    m[1].flags != I2C_M_RD || m[0].addr != m[1].addr)
		goto invalid;
	if (caller_reg)
		*caller_reg = CHG(INT);
	reg = *m[0].buf;
	target = m[0].addr;
	if (inject_at == wire) {
		injections++;
		return inject_rc;
	}
	if (target == FG && m[1].len == 2 &&
	    (reg == SOCREP || reg == VCELL || reg == CURRENT_REG)) {
		m[1].buf[0] = 3;
		m[1].buf[1] = 100;
		return 2;
	}
	if (m[1].len != 1)
		goto invalid;
	if (target == TOP && reg == MAX77705_PMIC_REG_PMICID1)
		val = chip.id;
	else if (target == TOP && reg == MAX77705_PMIC_REG_PMICREV)
		val = chip.rev;
	else if (target == PORT && reg == BC)
		val = chip.bc;
	else if (target == PORT && reg == CC0)
		val = chip.cc0;
	else if (target == PORT && reg == CC1)
		val = chip.cc1;
	else if (target == PORT && reg == PD0)
		val = chip.pd0;
	else if (target == PORT && reg == PD1)
		val = chip.pd1;
	else if (target == CHARGER && reg == CHG(CNFG_00)) {
		if (flip && !--flip)
			chip.mode = next_mode; /* autonomous change on second pass */
		val = chip.mode;
	} else if (target == CHARGER && reg == CHG(INT_OK))
		val = chip.ok;
	else if (target == CHARGER && reg == CHG(DETAILS_00))
		val = chip.input;
	else if (target == CHARGER && reg == CHG(CNFG_12))
		val = chip.select;
	else if (target == CHARGER && reg == CHG(DETAILS_01))
		val = detail;
	else if (target == CHARGER && reg == CHG(CNFG_06))
		val = prot;
	else if (target == DIRECT && reg == DC_ID)
		val = dc_id;
	else if (target == DIRECT && reg == DC_STATE)
		val = chip.direct;
	else if (target == DIRECT && reg == DC_CONTROL)
		val = chip.ctrl;
	else
		goto invalid;
	m[1].buf[0] = val;
	return 2;
invalid:
	malformed++;
	return -EPROTO;
}

static int transactions(void)
{
	u8 cmd[] = { CHG(CNFG_00), 15 }, data[2] = {};
	struct i2c_msg m[] = {
		{ .addr = CHARGER, .buf = cmd, .len = 2 },
		{ .addr = CHARGER, .buf = data, .len = 1, .flags = I2C_M_RD },
	};
	union i2c_smbus_data word = { .byte = 15 };
	unsigned int before = wire;
	static const unsigned int targets[] = { TOP, PORT, CHARGER, DIRECT, FG };

	for (step = 0; step < ARRAY_SIZE(targets); step++) {
		m[0].addr = m[1].addr = targets[step];
		EXPECT("direct_write", i2c_transfer(&bus, m, 1), -EPERM);
		EXPECT("write_then_read", i2c_transfer(&bus, m, 2), -EPERM);
	}
	m[0].addr = m[1].addr = CHARGER;
	EXPECT("smbus_write", i2c_smbus_xfer(&bus, CHARGER, 0, I2C_SMBUS_WRITE,
		CHG(CNFG_00), I2C_SMBUS_BYTE_DATA, &word), -EPERM);
	m[0].len = 1;
	m[1].flags = 0;
	EXPECT("two_writes", i2c_transfer(&bus, m, 2), -EPERM);
	m[1].flags = I2C_M_RD | I2C_M_NOSTART;
	EXPECT("nostart", i2c_transfer(&bus, m, 2), -EPERM);
	m[1].flags = I2C_M_RD;
	m[0].flags = I2C_M_TEN;
	EXPECT("tenbit", i2c_transfer(&bus, m, 2), -EPERM);
	m[0].flags = 0;
	m[1].addr = PORT;
	EXPECT("mixed", i2c_transfer(&bus, m, 2), -EPERM);
	m[1].addr = CHARGER;
	m[1].len = 2;
	EXPECT("overread", i2c_transfer(&bus, m, 2), -EPERM);
	m[1].len = 1;
	cmd[0] = CHG(INT);
	EXPECT("irq_latch", i2c_transfer(&bus, m, 2), -EPERM);
	EXPECT("nothing_forwarded", wire, before);
	cmd[0] = CHG(CNFG_00);
	m[0].flags |= I2C_M_DMA_SAFE;
	m[1].flags |= I2C_M_DMA_SAFE;
	caller_reg = cmd;
	EXPECT("private_copy", i2c_transfer(&bus, m, 2), 2);
	caller_reg = NULL;
	EXPECT("readback", data[0], chip.mode);
	EXPECT("meter_word", i2c_smbus_xfer(&bus, FG, 0, I2C_SMBUS_READ,
		SOCREP, I2C_SMBUS_WORD_DATA, &word), 0);
	EXPECT("raw_soc", word.word, 25603);
	return 0;
}

static int stock_cases(void)
{
	struct g0q_sample out;
	union i2c_smbus_data data;

	/* Replay each cohort against separate synthetic defaults. In particular
	 * a stock mode byte is not contemporaneous with the route observer. */
	reset_sample();
	for (step = 0; step < ARRAY_SIZE(charge); step++) {
		chip.mode = charge[step].mode;
		chip.ok = charge[step].ok;
		chip.input = charge[step].input;
		chip.select = charge[step].select;
		detail = charge[step].detail;
		prot = charge[step].prot;
		EXPECT("stock_buck", g0q_pair(&bus, &out), 0);
		EXPECT("mode_unmodified", out.mode, charge[step].mode);
		EXPECT("meter_detail", i2c_smbus_xfer(&bus, CHARGER, 0, I2C_SMBUS_READ,
			CHG(DETAILS_01), I2C_SMBUS_BYTE_DATA, &data), 0);
		EXPECT("detail_unmodified", data.byte, detail);
		EXPECT("meter_protection", i2c_smbus_xfer(&bus, CHARGER, 0, I2C_SMBUS_READ,
			CHG(CNFG_06), I2C_SMBUS_BYTE_DATA, &data), 0);
		EXPECT("protection_unmodified", data.byte, prot);
	}
	reset_sample();
	for (step = 0; step < ARRAY_SIZE(port); step++) {
		chip.bc = port[step].bc;
		chip.cc0 = port[step].cc0;
		chip.cc1 = port[step].cc1;
		chip.pd0 = port[step].pd0;
		chip.pd1 = port[step].pd1;
		EXPECT("stock_port", g0q_pair(&bus, &out), 0);
		EXPECT("event_unmodified", out.pd0, port[step].pd0);
	}
	pr_info("G0Q_STOCK charge=%zu port=%zu\n", ARRAY_SIZE(charge), ARRAY_SIZE(port));
	return 0;
}

static int cases(void)
{
	struct g0q_sample out;
	unsigned int stable = 0, detached = 0, before, reads;
	int rc;

	reset_sample();
	rc = stock_cases();
	if (rc)
		return rc;
	reset_sample();
	rc = transactions();
	if (rc)
		return rc;
	/* Only the four historical fields are phone data. */
	for (step = 0; step < ARRAY_SIZE(history); step++) {
		chip.id = history[step].id;
		chip.rev = history[step].rev;
		chip.bc = history[step].bc;
		chip.cc0 = history[step].cc0;
		rc = g0q_pair(&bus, &out);
		if (history[step].bc == 0 && history[step].cc0 == 0) {
			EXPECT("recorded_detach", rc, -EPERM);
			detached++;
		} else {
			EXPECT("recorded_pc", rc, 0);
			stable++;
		}
	}
	pr_info("G0Q_HISTORY sink=%u detached=%u\n", stable, detached);
	reset_sample();
	for (step = 0; step < 16; step++) {
		chip.mode = step | BIT(4);
		EXPECT("mode", g0q_pair(&bus, &out), step >= 4 && step <= 7 ? 0 : -EPERM);
	}
	reset_sample();
	for (step = 0; step < 8; step++) {
		chip.cc0 = BIT(7) | step;
		EXPECT("cc", g0q_pair(&bus, &out), step == 1 ? 0 : -EPERM);
	}
	reset_sample();
	chip.bc = 0;
	EXPECT("no_vbus", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	chip.direct = 3 << 6;
	EXPECT("reverse", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	chip.id ^= 1;
	EXPECT("wrong_part", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	chip.rev++;
	EXPECT("wrong_pass", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	dc_id++;
	EXPECT("wrong_converter", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	chip.pd0 = 7; /* DR_Swap RX is not an invalid last message. */
	chip.pd1 = BIT(4);
	EXPECT("ufp", g0q_pair(&bus, &out), 0);
	chip.pd1 |= BIT(7);
	EXPECT("dfp", g0q_pair(&bus, &out), 0);
	chip.pd0 = 8;
	flip = 2;
	EXPECT("firmware_pr_swap", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	next_mode = 4;
	flip = 2;
	EXPECT("buck_change", g0q_pair(&bus, &out), -EPERM);
	reset_sample();
	for (step = 0; step < 256; step++) {
		chip.pd0 = step;
		chip.pd1 = 255 - step;
		EXPECT("pd_observation_only", g0q_classify(&chip), 0);
	}
	reset_sample();
	before = wire;
	EXPECT("complete_pair", g0q_pair(&bus, &out), 0);
	reads = wire - before;

	for (step = 1; step <= reads; step++) {
		inject_at = wire + step;
		inject_rc = step & 1 ? 1 : -EREMOTEIO;
		EXPECT("transport", g0q_pair(&bus, &out), -EPERM);
		EXPECT("stop_at_fault", wire, inject_at);
	}
	EXPECT("injections", injections, reads);
	reset_sample();
	EXPECT("before_pulse", g0q_pair(&bus, &out), 0);
	before = wire;
	WRITE_ONCE(chip.mode, 14);
	EXPECT("pulse_observed_by_model", READ_ONCE(chip.mode), 14);
	WRITE_ONCE(chip.mode, 5);
	EXPECT("no_linux_transaction", wire, before);
	EXPECT("after_pulse", g0q_pair(&bus, &out), 0);
	pr_info("G0Q_PULSE before=5 independent=14 after=5 host=blocked\n");
	EXPECT("bad_transport_calls", malformed, 0);
	pr_info("G0Q_PASS checks=%u faults=%u bad_forwarded=%u\n",
		tested, injections, malformed);
	return 0;
}

static int __init model_init(void)
{
	int ret;

	if (!of_machine_is_compatible("linux,dummy-virt"))
		return g0q_deny("virt_model", 0, "1");
	ret = i2c_add_adapter(&bus);
	if (ret)
		return g0q_deny("register_model", ret, "0");
	ret = cases();
	if (ret)
		i2c_del_adapter(&bus);
	return ret;
}
module_init(model_init);
MODULE_DESCRIPTION("FYG8 no-write algorithm, virtual register test only");
MODULE_LICENSE("GPL");

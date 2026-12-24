/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Dedicated FYG8 read-only experiment. Include between the GENI transport
 * and algorithm in the built-in driver. No write-capable state, including
 * before the first sample or when the sample fails. No role-switch API.
 * This restricts Linux transactions, not independent silicon or firmware.
 */
#include <linux/mfd/max77705-private.h>
#include "bindings.h"

#if !IS_ENABLED(CONFIG_USB_DWC3_GADGET) || IS_ENABLED(CONFIG_USB_DWC3_DUAL_ROLE) || \
    IS_ENABLED(CONFIG_USB_DWC3_HOST) || IS_ENABLED(CONFIG_MFD_MAX77705)
#error "This observer requires the peripheral-only kernel without a MAX MFD"
#endif

static int g0q_deny(const char *check, int measured, const char *limit)
{
	pr_notice("G0Q_RO check=%s measured=%d limit=%s deny=1\n",
		  check, measured, limit);
	return -EPERM;
}

/* Preserve only the existing meter's word reads in addition to status
 * and identity. Never whitelist an entire register range. */
static unsigned int g0q_width(u16 target, u8 reg)
{
	if (target == FG)
		return (reg == SOCREP || reg == VCELL || reg == CURRENT_REG) ? 2 : 0;
	if (target == TOP)
		return reg == MAX77705_PMIC_REG_PMICID1 || reg == MAX77705_PMIC_REG_PMICREV;
	if (target == PORT)
		return reg == BC || reg == CC0 || reg == CC1 || reg == PD0 || reg == PD1;
	if (target == CHARGER)
		return reg == CHG(INT_OK) || reg == CHG(DETAILS_00) ||
		       reg == CHG(DETAILS_01) || reg == CHG(CNFG_00) ||
		       reg == CHG(CNFG_06) || reg == CHG(CNFG_12);
	if (target == DIRECT)
		return reg == DC_ID || reg == DC_STATE || reg == DC_CONTROL;
	return 0;
}

/* Both FIFO and GPI are downstream of this single entrance. GENI has
 * no native SMBus or atomic side entry. Reconstruct the transaction from
 * local copies, including the pointer byte. Do not pass through DMA_SAFE. */
static int g0q_read_only(struct i2c_adapter *a, struct i2c_msg *msg, int count)
{
	struct i2c_msg pair[2];
	u8 reg, data[2] = {};
	unsigned int width;
	int rc;

	if (count != 2)
		return g0q_deny("messages", count, "2");
	if (!msg || !msg[0].buf || !msg[1].buf)
		return g0q_deny("buffers_present", 0, "1");
	pair[0] = msg[0];
	pair[1] = msg[1];
	if (pair[0].len != 1)
		return g0q_deny("selector_bytes", pair[0].len, "1");
	if (pair[0].flags & ~I2C_M_DMA_SAFE)
		return g0q_deny("selector_flags", pair[0].flags, "write_or_dma_safe_write");
	if ((pair[1].flags & ~I2C_M_DMA_SAFE) != I2C_M_RD)
		return g0q_deny("reply_flags", pair[1].flags, "read_or_dma_safe_read");
	if (pair[0].addr != pair[1].addr)
		return g0q_deny("same_target", 0, "1");
	reg = *pair[0].buf;
	width = g0q_width(pair[0].addr, reg);
	if (!width)
		return g0q_deny("selector_in_table", 0, "1");
	if (pair[1].len != width)
		return g0q_deny("reply_bytes", pair[1].len, width == 1 ? "1" : "2");

	pair[0].buf = &reg;
	pair[0].flags = 0;
	pair[1].buf = data;
	pair[1].flags = I2C_M_RD;
	rc = geni_i2c_xfer(a, pair, 2);
	if (rc != 2) {
		g0q_deny("completed_messages", rc, "2");
		return rc < 0 ? rc : -EIO;
	}
	memcpy(msg[1].buf, data, width);
	return 2;
}

struct g0q_sample {
	u8 id, rev, bc, cc0, cc1, pd0, pd1, mode, ok, input, select, direct, ctrl;
};

/* Numeric limits here describe a sample, never a permit. No requirement
 * for a particular last PD message, resistor ID, negotiated current,
 * orientation, battery percentage or interval between unrelated events. */
static int g0q_classify(const struct g0q_sample *s)
{
	unsigned int mode = s->mode & 15;

	if ((s->cc0 & 7) != 1)
		return g0q_deny("cc_state", s->cc0 & 7, "1_sink");
	if (!(s->bc & BIT(7)))
		return g0q_deny("vbus_present", 0, "1");
	if (mode == 11)
		return g0q_deny("mode_defined", mode, "0..10,12..15");
	if (mode & BIT(3))
		return g0q_deny("boost", mode, "0..7");
	if (!(mode & BIT(2)))
		return g0q_deny("buck", mode, "4..7");
	if ((s->direct >> 6) > 1)
		return g0q_deny("direct_state", s->direct >> 6, "0..1_inactive");
	return 0;
}

static int g0q_read(struct i2c_adapter *a, u8 target, u8 reg, u8 *value)
{
	struct i2c_msg pair[] = {
		{ .addr = target, .buf = &reg, .len = 1 },
		{ .addr = target, .buf = value, .len = 1, .flags = I2C_M_RD },
	};
	int ret = __i2c_transfer(a, pair, ARRAY_SIZE(pair));

	return ret == 2 ? 0 : ret < 0 ? ret : -EIO;
}

static int g0q_sample_once(struct i2c_adapter *a, struct g0q_sample *s)
{
	int rc;
	u8 direct_id;

#define GET(chip, reg, field) do { \
	rc = g0q_read(a, chip, reg, &s->field); \
	if (rc) return g0q_deny("read_" #field, rc, "0"); \
} while (0)
	GET(TOP, MAX77705_PMIC_REG_PMICID1, id);
	GET(TOP, MAX77705_PMIC_REG_PMICREV, rev);
	if (s->id != G0Q_ID)
		return g0q_deny("part", s->id, __stringify(G0Q_ID));
	if ((s->rev & MAX77705_REVISION_MASK) != MAX77705_PASS2)
		return g0q_deny("revision", s->rev & MAX77705_REVISION_MASK, "2");
	GET(CHARGER, CHG(CNFG_00), mode);
	GET(PORT, BC, bc);
	GET(PORT, CC0, cc0);
	GET(PORT, CC1, cc1);
	GET(PORT, PD0, pd0);
	GET(PORT, PD1, pd1);
	GET(CHARGER, CHG(INT_OK), ok);
	GET(CHARGER, CHG(DETAILS_00), input);
	GET(CHARGER, CHG(CNFG_12), select);
	pr_info("G0Q_RO bc=%u cc0=%u cc1=%u pd0=%u pd1=%u cnfg00=%u ok=%u input=%u select=%u\n",
		s->bc, s->cc0, s->cc1, s->pd0, s->pd1, s->mode, s->ok, s->input, s->select);
	rc = g0q_read(a, DIRECT, DC_ID, &direct_id);
	if (rc)
		return g0q_deny("read_direct_id", rc, "0");
	if (direct_id != DC_EXPECT)
		return g0q_deny("direct_id", direct_id, __stringify(DC_EXPECT));
	GET(DIRECT, DC_STATE, direct);
	GET(DIRECT, DC_CONTROL, ctrl);
	pr_info("G0Q_RO direct=%u control=%u\n", s->direct, s->ctrl);
#undef GET
	return g0q_classify(s);
}

static int g0q_pair(struct i2c_adapter *a, struct g0q_sample *sample)
{
	struct g0q_sample next;
	int rc;

	if (!i2c_trylock_bus(a, I2C_LOCK_SEGMENT))
		return g0q_deny("bus_available", 0, "1");
	rc = g0q_sample_once(a, sample);
	if (!rc)
		rc = g0q_sample_once(a, &next);
	i2c_unlock_bus(a, I2C_LOCK_SEGMENT);
	if (rc)
		return rc;
	if ((sample->mode & 15) != (next.mode & 15))
		return g0q_deny("mode_change", (sample->mode ^ next.mode) & 15, "0");
	*sample = next;
	return 0;
}

static ssize_t g0q_snapshot_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct g0q_sample s = {};
	int rc = g0q_pair(to_i2c_adapter(dev), &s);

	if (rc)
		return rc;
	g0q_deny("independent_inhibit", 0, "1");
	return sysfs_emit(buf, "sample=sink mode=%u host=blocked inhibit=unknown\n",
			  s.mode & 15);
}

static DEVICE_ATTR_ADMIN_RO(g0q_snapshot);
static struct attribute *g0q_attrs[] = {
	&dev_attr_g0q_snapshot.attr, NULL
};
ATTRIBUTE_GROUPS(g0q);

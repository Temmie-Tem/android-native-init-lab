// SPDX-License-Identifier: GPL-2.0
#include <linux/i2c.h>
#include <linux/spmi.h>
#include <soc/qcom/qcom-spmi-pmic.h>
#include <linux/unaligned.h>
#include "bindings.h"

#if defined(CONFIG_MFD_MAX77705) || defined(CONFIG_QCOM_SPMI_ADC5) || defined(CONFIG_IIO)
#error "Unexpected PMIC or ADC owner"
#endif

struct snapshot {
	u8 id, rev, bc, cc, fault, ok, input, detail, source, cv, path, limit, protect, mode;
};

#if MODEL
#include "model.h"
#else
static struct i2c_adapter *bus;
static struct spmi_device *adc;

static bool acquire_se0(void)
{
	struct device_node *se = of_find_node_by_path(SE0_PATH);
	struct i2c_adapter *a = i2c_get_adapter(0);
	bool good = a && se && se == a->dev.of_node && !a->retries &&
		i2c_check_functionality(a, I2C_FUNC_I2C);

	of_node_put(se);
	if (good)
		bus = a;
	else if (a)
		i2c_put_adapter(a);
	return good;
}

static bool lock_bus(void)
{
	return !bus->retries && i2c_trylock_bus(bus, I2C_LOCK_SEGMENT);
}

static void unlock_bus(void)
{
	i2c_unlock_bus(bus, I2C_LOCK_SEGMENT);
}

static bool max_read(u8 addr, u8 reg, u8 *buf, int len)
{
	struct i2c_msg msgs[] = {
		{ .addr = addr, .len = 1, .buf = &reg },
		{ .addr = addr, .flags = I2C_M_RD, .len = len, .buf = buf },
	};

	return !bus->retries && __i2c_transfer(bus, msgs, 2) == 2;
}

/* Only the controller already serving the bound PM8150. No new driver probe.
 * SID4 has no Linux child in this exact DT. Check its type before ADC access. */
static bool acquire_adc(void)
{
	struct device_node *np = of_find_node_by_path(PM_PATH);
	struct spmi_device *pm = np ? spmi_find_device_by_of_node(np) : NULL;
	u8 who[2];
	bool ok = false;

	of_node_put(np);
	if (!pm)
		return false;
	if (pm->usid || spmi_ext_register_readl(pm, 0x104, who, 2) ||
	    who[0] != 0x51 || who[1] != PM8150_SUBTYPE)
		goto out;
	adc = spmi_device_alloc(pm->ctrl);
	if (!adc)
		goto out;
	adc->usid = 4;
	ok = !spmi_ext_register_readl(adc, 0x104, who, 2) &&
	     who[0] == 0x51 && who[1] == PM8150L_SUBTYPE;
out:
	spmi_device_put(pm);
	return ok;
}

static bool adc_read5(u8 reg, u8 *buf, int n)
{
	return !spmi_ext_register_readl(adc, 0x3100 + reg, buf, n);
}

static void release_bus(void)
{
	if (adc)
		spmi_device_put(adc);
	if (bus)
		i2c_put_adapter(bus);
}
#endif

static bool byte_in(u8 addr, u8 reg, u8 *v)
{
	return max_read(addr, reg, v, 1);
}

static bool snapshot(struct snapshot *s)
{
	return byte_in(0x66, 0, &s->id) && s->id == 0x15 &&
		byte_in(0x66, 1, &s->rev) && (s->rev & 7) == 2 &&
		byte_in(0x25, 8, &s->bc) && byte_in(0x25, 10, &s->cc) &&
		byte_in(0x25, 11, &s->fault) &&
		byte_in(0x69, 0xb2, &s->ok) && byte_in(0x69, 0xb3, &s->input) &&
		byte_in(0x69, 0xb4, &s->detail) && byte_in(0x69, 0xbe, &s->source) &&
		byte_in(0x69, 0xbb, &s->cv) && byte_in(0x69, 0xc3, &s->path) &&
		byte_in(0x69, 0xc0, &s->limit) && byte_in(0x69, 0xbd, &s->protect) &&
		byte_in(0x69, 0xb7, &s->mode);
}

static bool acceptable(const struct snapshot *s)
{
	unsigned int pin = s->cc >> 6;

	return s->id == 0x15 && (s->rev & 7) == 2 &&
		(s->bc == 0x81 || s->bc == 0x82) && (s->cc & 7) == 1 &&
		(pin == 1 || pin == 2) && !(s->fault & ~9) &&
		(s->ok & 0x60) == 0x40 && (s->input & 0x78) == 0x60 &&
		(s->protect & 12) == 12 && !(s->source & 2) &&
		s->path == 0x68 && s->cv == 0x13 && s->limit == 0x23 &&
		((s->mode & ~0x11) == 4) &&
		((s->mode & 1) ? (s->detail >= 0x31 && s->detail <= 0x34) :
				 s->detail == 0x38);
}

static bool gauge_word(u8 reg, u16 *word)
{
	u8 b[2];

	if (!max_read(0x36, reg, b, sizeof(b)))
		return false;
	*word = get_unaligned_le16(b);
	return true;
}

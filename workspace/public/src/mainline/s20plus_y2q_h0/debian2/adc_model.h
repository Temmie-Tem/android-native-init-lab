// SPDX-License-Identifier: GPL-2.0-only
static u8 virtual_cfg[5];
static bool pending_shot;

static bool acquire_adc(void) { return true; }
static bool model_adc_write(int i, u8 val)
{
	static const u8 expected[] = { 0x18, 0, 0x52, 2, 0x80, 0x80 };

	if (i >= ARRAY_SIZE(expected) || val != expected[i])
		return false;
	if (i < 5)
		virtual_cfg[i] = val;
	else
		pending_shot = true;
	return true;
}

static bool adc_read5(u8 reg, u8 *buf, int n)
{
	if (reg == 0x42 && n == 5)
		memcpy(buf, virtual_cfg, 5);
	else if (reg == 8 && n == 1) {
		*buf = pending_shot && !fault("lab,panel-adc-old") ? 2 : 1;
		pending_shot = false;
	} else if (reg == 0x50 && n == 2)
		put_unaligned_le16(fault("lab,panel-adc-hot") && ktime_get_seconds() >= 575 ?
				   9000 : 13800, buf);
	else
		return false;
	return true;
}

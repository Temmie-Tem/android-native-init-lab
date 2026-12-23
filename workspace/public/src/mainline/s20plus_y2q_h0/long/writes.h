// SPDX-License-Identifier: GPL-2.0
/* The only power-bus writes added to base2. Numeric registers are hexadecimal.
 * C = G986N battery_v2/max77705_charger.c, A = iio/adc/qcom-spmi-adc5.c.
 *
 * Target           Old             New                Stock          Confirmation
 * MAX 69:B7        05 or 15        04 or 14           C1605-09,1716  entire byte
 * MAX 69:B7        04 or 14        05 or 15           C1595-97,1716  entire byte
 * MAX 69:BD        open [3:2]=3    no write           C89-101        unchanged
 * SID4 ADC5 +42    d               (d & 83) | 18      A340-354,518   config
 * SID4 ADC5 +43    a               a & f8             A498-500,522   config
 * SID4 ADC5 +44    channel         52                 A502-3,526     config
 * SID4 ADC5 +45    delay           (delay & f0) | 02  A505-7,530     config
 * SID4 ADC5 +46    enable          enable | 80        A509-10,534    config
 * SID4 ADC5 +47    idle            80                 A512-13,544    busy then EOC
 *
 * Never unlock, relock, initialize, kick a timer, adjust a limit or retry.
 * The ADC is a single-shot sensor, not the charger. No generic write API.
 */
static bool start_conversion(const u8 old[5])
{
	const u8 b[] = { (old[0] & 0x83) | 0x18, old[1] & 0xf8, 0x52,
			 (old[3] & 0xf0) | 2, old[4] | 0x80, 0x80 };
	u8 check[5];
	int i;

	for (i = 0; i < ARRAY_SIZE(b); i++) {
		if (i == 5 && (!adc_read5(0x42, check, 5) || memcmp(check, b, 5)))
			return false;
#if MODEL
		if (!model_adc_write(i, b[i]))
			return false;
#else
		if (spmi_ext_register_writel(adc, 0x3142 + i, &b[i], 1))
			return false;
#endif
	}
	return true;
}

/* Caller holds SE0 across the snapshots and the complete write/readback. */
static bool switch_bit(const struct snapshot *before, bool enable, int epoch, u64 until)
{
	struct snapshot now;
	u8 msg[] = { 0xb7, before->mode ^ 1 };
	u8 mode, protect;

	if (!acceptable(before) || !!(msg[1] & 1) != enable ||
	    !snapshot(&now) || memcmp(&now, before, sizeof(now)) ||
	    (enable && !permit_on(epoch)) || ktime_get_ns() >= until)
		return false;
	/* From dispatch until full off readback, old or new may be on. */
	WRITE_ONCE(last_charge_check, jiffies);
	smp_store_release(&possibly_on, true);
#if MODEL
	if (!model_mode_write(msg))
		return false;
#else
	{
		struct i2c_msg m = { .addr = 0x69, .len = sizeof(msg), .buf = msg };

		if (bus->retries || __i2c_transfer(bus, &m, 1) != 1)
			return false;
	}
#endif
	return byte_in(0x69, 0xb7, &mode) && mode == msg[1] &&
		byte_in(0x69, 0xbd, &protect) && protect == before->protect;
}

// SPDX-License-Identifier: GPL-2.0-only
/* Guest-only PM8150C register model with real conversion time. Every access
 * outside the reviewed set, and every unexpected value, fails the test. */
static u8 vcfg[5];
static u16 vdata;
static u64 vdone;
static bool vpending, vever;

static enum adc_step adc_open(void) { return ADC_OK; }
static void adc_close(void) { }

static bool adc_dead(void)
{
	/* A bus that fails for the first 8 s of sampling, or for good later. */
	static u64 first;

	first = first ?: ktime_get_ns();
	return (fault("lab,panel-adc-glitch") && ktime_get_ns() < first + 8*NSEC_PER_SEC) ||
	       (fault("lab,panel-adc-lost") && ktime_get_seconds() >= 575);
}

static u16 adc_input(void)
{
	if (!vcfg[2])
		return 0xfffe;	/* ground, slightly negative */
	if (fault("lab,panel-adc-open"))
		return 0x70e4;
	if (fault("lab,panel-adc-cold"))
		return 20000;
	if (fault("lab,panel-adc-warm") || (fault("lab,panel-adc-hot") && ktime_get_seconds() >= 575))
		return 9000;
	return 13800 + ktime_get_seconds() % 7;
}

static int adc_reg_write(u16 addr, u8 val)
{
	static const u8 expected[] = { 0x18, 0, 0x52, 2, 0x80 };

	if (adc_dead())
		return -EIO;
	if (addr >= 0x3142 && addr <= 0x3146) {
		int i = addr - 0x3142;

		if (vpending || (val != expected[i] && (i != 2 || val)))
			pr_err("H0_ERROR adc config\n");
		vcfg[i] = val;
	} else if (addr == 0x3147 && val == 0x80 && !vpending && vcfg[4] == 0x80) {
		if (fault("lab,panel-adc-old"))
			return 0;
		vpending = vever = true;
		vdone = ktime_get_ns() + (fault("lab,panel-adc-slow") ? 25 : 1) * 700000ULL;
	} else {
		pr_err("H0_ERROR adc write\n");
	}
	return 0;
}

static int adc_reg_read(u16 addr, u8 *buf, int n)
{
	if (adc_dead())
		return -EIO;
	if (vpending && ktime_get_ns() >= vdone && !fault("lab,panel-adc-stuck")) {
		vpending = false;
		vdata = adc_input();
	}
	if (addr == 0x104 && n == 2) {
		buf[0] = 0x51;
		buf[1] = fault("lab,panel-adc-sid") ? PM8150L_SUBTYPE : PM8150C_SUBTYPE;
	} else if (addr == 0xc440 && n == 7) {
		memset(buf, 0, 7);
	} else if (addr == 0x3108 && n == 1) {
		*buf = vpending && !fault("lab,panel-adc-quiet") ? 2 : (vever || fault("lab,panel-adc-old") || fault("lab,panel-adc-quiet")) ? 1 : 0;
		if (fault("lab,panel-adc-fault") && !vpending && vever && vcfg[2])
			*buf |= 0x80;
	} else if (addr == 0x3142 && n == 5) {
		memcpy(buf, vcfg, 5);
	} else if (addr == 0x3144 && n == 1) {
		*buf = vcfg[2];
	} else if (addr == 0x3150 && n == 2) {
		/* Data kept from before the guest started. */
		put_unaligned_le16(fault("lab,panel-adc-old") ? 13800 : vdata, buf);
	} else {
		pr_err("H0_ERROR adc read\n");
	}
	return 0;
}

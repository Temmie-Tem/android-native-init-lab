// SPDX-License-Identifier: GPL-2.0
/* Only in the dummy-HCD kernel. Replace transactions, not the policy. */
struct rig {
	u8 mode, cfg[5], pending;
	unsigned int shots, posts, reads, cycles;
	bool locked, lost, bad_ack, drift, suppress_busy, timeout;
	int fail_at, corrupt;
	u16 code, soc, cell;
	s16 amps;
};
static struct rig rig;

static void reset_rig(u8 mode)
{
	rig = (struct rig){ .mode = mode, .soc = 70 * 256, .cell = 51840,
			    .code = 13800, .fail_at = -1, .amps = 0 };
}

static bool acquire_se0(void)
{
	reset_rig(fault("lab,p-entry-off") ? 4 : 0x15);
	rig.lost = fault("lab,p-lost");
	rig.bad_ack = fault("lab,p-readback");
	rig.drift = fault("lab,p-drift");
	rig.suppress_busy = fault("lab,p-old");
	rig.timeout = fault("lab,p-timeout");
	return !fault("lab,p-no-bus");
}
static bool acquire_adc(void) { return !fault("lab,p-no-adc"); }
static bool lock_bus(void)
{
	if (fault("lab,p-busy") || rig.locked ||
	    (fault("lab,p-on-lost") && rig.posts == 2))
		return false;
	rig.locked = true;
	return true;
}
static void unlock_bus(void) { rig.locked = false; }
static void release_bus(void)
{
	pr_info("Y2Q_SIM posts=%u final=%02x shots=%u locked=%u\n",
		rig.posts, rig.mode, rig.shots, rig.locked);
}

static bool max_read(u8 addr, u8 reg, u8 *buf, int len)
{
	u16 v;

	if (!rig.locked || len != (addr == 0x36 ? 2 : 1))
		return false;
	switch (addr * 256 + reg) {
	case 0x6600: v = fault("lab,p-id") ? 5 : 0x15; break;
	case 0x6601: v = 2; break;
	case 0x2508: v = 0x82; break;
	case 0x250a: v = 0xb1; break;
	case 0x250b: v = fault("lab,p-wet") ? 4 : 0; break;
	case 0x69b2: v = fault("lab,p-wireless") ? 0xff : 0xdf; break;
	case 0x69b3: v = 0xe0; break;
	case 0x69b4: v = fault("lab,p-wdt") ? 0x3b : rig.mode & 1 ? 0x32 : 0x38; break;
	case 0x69b7:
		v = rig.mode;
		if ((rig.drift && ++rig.reads >= 3) || (rig.posts && rig.bad_ack))
			v ^= 1;
		break;
	case 0x69bd: v = fault("lab,p-locked") ? 0x60 : 0x6c; break;
	case 0x69be: v = 0x34; break;
	case 0x69bb: v = 0x13; break;
	case 0x69c0: v = 0x23; break;
	case 0x69c3: v = 0x68; break;
	case 0x3600: v = fault("lab,p-absent") ? 8 : 0; break;
	case 0x3606: v = rig.soc; break;
	case 0x3609: v = rig.cell; break;
	case 0x360a:
		if (fault("lab,p-missing"))
			return false;
		v = rig.amps;
		break;
	default: return false;
	}
	if (len == 2)
		put_unaligned_le16(v, buf);
	else
		*buf = v;
	return true;
}

static bool model_mode_write(u8 *msg)
{
	if (!rig.locked || msg[0] != 0xb7 || (msg[1] ^ rig.mode) != 1)
		return false;
	rig.posts++;
	rig.mode = msg[1];
	pr_info("Y2Q_SIM mode=%02x post=%u\n", rig.mode, rig.posts);
	return !rig.lost;
}

static bool model_adc_write(int i, u8 v)
{
	static const u8 expect[] = {0x18, 0, 0x52, 2, 0x80, 0x80};

	if (rig.locked || i == rig.fail_at || v != expect[i])
		return false;
	if (i < 5)
		rig.cfg[i] = v;
	else {
		rig.pending = 1;
		rig.shots++;
	}
	return true;
}

static bool adc_read5(u8 reg, u8 *buf, int n)
{
	if (reg == 0x42 && n == 5) {
		memcpy(buf, rig.cfg, 5);
		if (rig.corrupt)
			buf[2] ^= 1;
	} else if (reg == 8 && n == 1) {
		*buf = rig.pending && !rig.suppress_busy ? 2 : 1;
		if (!rig.timeout)
			rig.pending = 0;
	} else if (reg == 0x50 && n == 2) {
		put_unaligned_le16(rig.code, buf);
	} else {
		return false;
	}
	return true;
}

static void model_next(void)
{
	unsigned int n = rig.cycles++;

	rig.soc = 70 * 256;
	rig.cell = 51840; /* 4.05 V */
	if (!n)
		rig.soc = 80 * 256;
	if (n == 2)
		rig.soc = 60 * 256;
	if (n == 4)
		rig.cell = 53120; /* exactly 4.15 V */
	if (fault("lab,p-hot") && ktime_get_seconds() >= 12) {
		rig.code = 9000;
	}
	if (fault("lab,p-hot") || fault("lab,p-stuck")) {
		rig.soc = 70 * 256;
		rig.cell = 51840;
	}
	if (fault("lab,p-slow-adc") && !n)
		msleep(370);
	if (fault("lab,p-discharge")) {
		rig.soc = 80 * 256;
		rig.amps = -1200;
	}
	if (fault("lab,p-late-close") && atomic_read(&closing))
		msleep(320);
	if (fault("lab,p-on-hang") && n == 3)
		msleep(600000);
	if (fault("lab,p-stuck") && n == 2)
		msleep(600000);
	if (fault("lab,p-current"))
		rig.amps = 1200;
	if (fault("lab,p-current") || fault("lab,p-bad-exit"))
		rig.soc = 82 * 256;
	if (fault("lab,p-bad-exit") && n > 10)
		rig.code = 0;
}

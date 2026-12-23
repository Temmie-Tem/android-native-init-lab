// SPDX-License-Identifier: GPL-2.0
/* Register fixture, no device access. Count reads before any transition. */
static struct {
	bool locked, gauge;
	u8 mode;
	unsigned int snaps, posts;
} rig;

static bool acquire_se0(void)
{
	rig.mode = fault("lab,p-entry-off") ? 4 : fault("lab,p-five") ? 5 : 0x15;
	return !fault("lab,p-no-bus");
}
static bool lock_bus(void)
{
	if (fault("lab,p-busy") || rig.locked)
		return false;
	rig.locked = true;
	return true;
}
static void unlock_bus(void) { rig.locked = false; }
static void release_bus(void) {}

static bool max_read(u8 addr, u8 reg, u8 *buf, int len)
{
	u16 v;

	if (!rig.locked || len != (addr == 0x36 ? 2 : 1))
		return false;
	if (addr == 0x36 && !rig.gauge) {
		rig.gauge = true;
		pr_info("Y2Q_SIM first gauge posts=%u\n", rig.posts);
	}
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
		if (rig.posts && fault("lab,p-unreadable"))
			return false;
		if (rig.gauge && fault("lab,p-changed") && ktime_get_seconds() >= 10)
			v ^= 1;
		if (rig.posts && fault("lab,p-readback"))
			v ^= 0x10;
		if (!rig.posts && ++rig.snaps == 2) {
			if (fault("lab,p-drift"))
				v ^= 0x10;
			if (fault("lab,p-slow"))
				msleep(150);
		}
		break;
	case 0x69bd: v = fault("lab,p-locked") ? 0x60 :
			rig.posts && fault("lab,p-protect") ? 0x4c : 0x6c; break;
	case 0x69be: v = 0x34; break;
	case 0x69bb: v = 0x13; break;
	case 0x69c0: v = 0x23; break;
	case 0x69c3: v = 0x68; break;
	case 0x36d0:
		if (fault("lab,panel-steady"))
			return false;
		v = 4560;
		break;
	case 0x3600: v = fault("lab,p-absent") || (fault("lab,panel-gauge") && ktime_get_seconds() >= 575) ? 8 : 0x80; break;
	case 0x3606: v = fault("lab,panel-soc-high") ? 25626 : 25603; break;
	case 0x3608: v = 29 * 256 + 128; break;
	case 0x3609: v = fault("lab,panel-cell-high") ? 55680 : 55254; break;
	case 0x360a:
		if (fault("lab,panel-steady") && ktime_get_seconds() >= 575) {
			static bool missed;

			if (!missed) {
				missed = true;
				pr_info("Y2Q_SIM missed telemetry once\n");
				return false;
			}
		}
		if (fault("lab,p-missing"))
			return false;
		v = (u16)-400;
		break;
	default: return false;
	}
	if (len == 2)
		put_unaligned_le16(v, buf);
	else
		*buf = v;
	return true;
}

static bool model_mode_write(const u8 *msg)
{
	if (rig.gauge || !rig.locked || rig.posts || rig.snaps != 2 ||
	    msg[0] != 0xb7 || (msg[1] & 1) || (msg[1] ^ rig.mode) != 1) {
		pr_err("H0_ERROR illegal charger write\n");
		return false;
	}
	rig.posts++;
	rig.mode = msg[1];
	pr_info("Y2Q_SIM mode=%02x post=%u\n", rig.mode, rig.posts);
	if (fault("lab,p-stuck"))
		msleep(600000);
	return !fault("lab,p-lost");
}

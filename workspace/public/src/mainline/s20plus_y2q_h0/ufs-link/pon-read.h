// SPDX-License-Identifier: GPL-2.0-only
/* Fixed Gen2 PON reads via the SM8250 v5 observer channel. No write-data
 * aperture, PMIC write opcode, interrupt acknowledge, or UFS access. */
static int y2q_pon_apid(void __iomem *core, void __iomem *owners)
{
	u32 i, count, map, version = readl(core);
	int found = -1;

	if (version < 0x50000000 || version >= 0x70000000)
		return -1;
	count = readl(core + 4) & 0x7ff;
	if (!count || count > 512)
		return -1;
	for (i = 0; i < count; i++) {
		map = readl(core + 0x900 + 4 * i);
		if (((map >> 8) & 0xfff) != 8 || (readl(owners + 4 * i) & 7))
			continue;
		if (found >= 0)
			return -1;
		found = i;
	}
	return found;
}

static int y2q_pon_read(void __iomem *obs, u8 offset, unsigned int bytes,
			u8 *out)
{
	u32 status, word;
	unsigned int i;

	/* Observer EXT_READL, SID 0/peripheral 8 selected by APID, EE 0. */
	writel((1U << 27) | ((u32)offset << 4) | (bytes - 1), obs);
	for (i = 0; i < 1000; i++) {
		status = readl(obs + 8);
		if (status & 1) {
			if (status != 1)
				return -EIO;
			word = readl(obs + 0x18);
			for (i = 0; i < bytes; i++)
				out[i] = word >> (8 * i);
			return 0;
		}
		udelay(1);
	}
	return -ETIMEDOUT;
}

struct y2q_pon_image {
	u8 revision, subtype, key[12], reason[5];
};

static int y2q_pon_sample(void __iomem *obs, struct y2q_pon_image *s)
{
	static const u8 reason[] = { 0xc0, 0xc2, 0xc5, 0xc7, 0xca };
	u8 again[4];
	unsigned int i;

	if (y2q_pon_read(obs, 1, 1, &s->revision) ||
	    y2q_pon_read(obs, 5, 1, &s->subtype) || s->subtype != 4)
		return -ENODEV;
	for (i = 0; i < sizeof(s->key); i += 4)
		if (y2q_pon_read(obs, 0x40 + i, 4, s->key + i))
			return -EIO;
	for (i = 0; i < sizeof(reason); i++)
		if (y2q_pon_read(obs, reason[i], 1, s->reason + i))
			return -EIO;
	for (i = 0; i < sizeof(s->key); i += 4)
		if (y2q_pon_read(obs, 0x40 + i, 4, again) ||
		    memcmp(again, s->key + i, sizeof(again)))
			return -EAGAIN;
	return 0;
}

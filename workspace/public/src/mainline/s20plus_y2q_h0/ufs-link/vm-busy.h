// SPDX-License-Identifier: GPL-2.0-only
/* Test-only substitution for the five status reads in the virtual PCI model. */
static u32 y2q_vm_busy_read(void *ctx, unsigned int reg)
{
	static const unsigned int offsets[] = { 0x24, 0x58, 0x78, 0x60, 0x80 };
	u32 samples[ARRAY_SIZE(offsets)];
	unsigned int i;

	if (!of_property_read_u32_array(of_root, "lab,y2q-busy-samples", samples,
					ARRAY_SIZE(offsets))) {
		for (i = 0; i < ARRAY_SIZE(offsets); i++)
			if (reg == offsets[i])
				return samples[i];
	}
	return y2q_read(ctx, reg);
}

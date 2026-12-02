// SPDX-License-Identifier: GPL-2.0-only
/* Delay only the observer after a real virtual doorbell. In mode 2 the
 * disable write is dropped, so the subsequent HCE reads still return one. */
static u32 owned_fixture_mode;
static void __iomem *owned_fixture_base;

static void owned_fixture_write(u32 value, void __iomem *addr)
{
	if (owned_fixture_mode == 2 && addr == owned_fixture_base + REG_CONTROLLER_ENABLE) {
		pr_info("Y2Q_FIXTURE_DROP_HCE_DISABLE\n");
		return;
	}
	writel(value, addr);
	if ((owned_fixture_mode == 1 || owned_fixture_mode == 2) &&
	    addr == owned_fixture_base + REG_UTP_TRANSFER_REQ_DOOR_BELL)
		msleep(120);
}
#define OWNED_WRITE(val, addr) owned_fixture_write(val, addr)

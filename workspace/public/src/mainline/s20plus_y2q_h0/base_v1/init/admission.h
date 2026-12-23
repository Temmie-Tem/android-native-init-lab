// SPDX-License-Identifier: GPL-2.0
/* Samsung SM-G986N drivers/battery_v2/max77705_fuelgauge.c:474-521.
 * Before clamping, the normal reader truncates RepSOC to tenths of a
 * percent. Admit only the 100.0 bin above nominal, never 100.1 or higher.
 * The raw log keeps the original word. */
#define SOC256_MAX ((1001 * 256 - 1) / 10)

static const char *power_fault(bool charger_ok, bool accepted, int expected, u8 mode,
			       bool gauge_ok, u16 status, u16 soc, u16 cell)
{
	if (!charger_ok)
		return "charger-read";
	if (expected < 0 || mode != expected || (mode & 1))
		return "mode";
	if (!accepted)
		return "charger-state";
	if (!gauge_ok)
		return "gauge-read";
	if (status & (BIT(1) | BIT(3)))
		return "status-bits";
	if (!soc || soc > SOC256_MAX)
		return "soc";
	if (cell < 39680 || cell >= 55680)
		return "voltage";
	return NULL;
}

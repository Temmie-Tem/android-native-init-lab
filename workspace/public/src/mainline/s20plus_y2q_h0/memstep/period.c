// SPDX-License-Identifier: GPL-2.0
/* Keep the stock period read and the delayed CPUSS worker. No timing pool. */
#include <linux/init.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/y2q-ladder.h>
#include "mccc.h"

#if !IS_ENABLED(CONFIG_USB_DUMMY_HCD)
static void __iomem *period;

static int __init map_period(void)
{
	period = ioremap(Y2Q_PERIOD, sizeof(u32));
	return 0;
}
late_initcall(map_period);
#endif

unsigned int ladder_period(void)
{
#if IS_ENABLED(CONFIG_USB_DUMMY_HCD)
	return 1302;
#else
	return period ? readl_relaxed(period) : 0;
#endif
}

unsigned long long ladder_hz(unsigned int ps)
{
	return !ps || ps == U32_MAX ? 0 : div_u64(1000000000000ULL, ps);
}

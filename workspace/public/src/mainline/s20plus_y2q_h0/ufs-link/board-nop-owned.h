// SPDX-License-Identifier: GPL-2.0-only
#include <linux/iommu.h>
#ifdef Y2Q_CHECKED_RESET
#include "y2q-checked-reset.h"
#endif

/* The platform device, runtime PM vote and coherent mappings remain live.
 * Userspace can read a hold report, but orderly shutdown cannot release DMA. */
static struct y2q_owned y2q_board_trial = { .version = 0x300 };
static void y2q_owned_shutdown(struct platform_device *pdev)
{
	device_lock_assert(&pdev->dev);
	if (y2q_board_trial.consumed && !owned_recovery_ready(&y2q_board_trial)) {
		dev_err(&pdev->dev, "UFS stop unproved, retaining DMA mappings\n");
		for (;;)
			msleep(1000);
	}
}

static void y2q_board_nop(struct device *dev, void __iomem *b)
{
	struct y2q_nop_slot *s = &y2q_board_trial.hci.slot;
	struct iommu_domain *domain = iommu_get_domain_for_dev(dev);
#ifdef Y2Q_CHECKED_RESET
	struct y2q_reset reset = {};
#endif

	y2q_report.state = "guard";
	device_lock_assert(dev);
	if (system_state != SYSTEM_RUNNING || !domain || !iommu_is_dma_domain(domain) || !y2q_nop_idle(b) ||
	    readl(b + REG_CONTROLLER_STATUS) != 0x10f ||
	    readl(b + REG_UFS_VERSION) != y2q_board_trial.version)
		return;
	y2q_report.state = "resource";
	if (dma_set_mask_and_coherent(dev, DMA_BIT_MASK(32)))
		return;
	s->list = dmam_alloc_coherent(dev, PAGE_SIZE, &s->list_dma, GFP_KERNEL);
	s->command = dmam_alloc_coherent(dev, PAGE_SIZE, &s->command_dma, GFP_KERNEL);
	if (!s->list || !s->command || iommu_get_domain_for_dev(dev) != domain)
		return;
#ifdef Y2Q_CHECKED_RESET
	if (!y2q_reset_acquire(dev, &reset)) {
		if (reset.provider)
			put_device(&reset.provider->dev);
		return;
	}
#endif
	y2q_board_trial.hci.base = b;
	y2q_owned_once(&y2q_board_trial, &y2q_report);
#ifdef Y2Q_CHECKED_RESET
	y2q_assert_stuck_reset(dev, &y2q_board_trial, domain, &reset);
	put_device(&reset.provider->dev);
#endif
}

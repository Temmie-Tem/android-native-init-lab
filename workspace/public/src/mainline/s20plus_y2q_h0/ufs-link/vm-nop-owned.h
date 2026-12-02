// SPDX-License-Identifier: GPL-2.0-only
#include <linux/pci.h>

static struct y2q_owned owned_trial;
static void y2q_vm_attempt(void)
{
	struct pci_dev *dev = pci_get_device(0x1b36, 0x0013, NULL);
	struct y2q_swap *x = &owned_trial.hci;
	dma_addr_t allocation, old;
	void __iomem *b;
	u8 *canary;

	y2q_report.state = "resource";
	if (!dev || dev->class != 0x010901 || dev->driver ||
	    of_property_read_u32(of_root, "lab,y2q-nop", &owned_fixture_mode) || owned_fixture_mode > 3 ||
	    pci_enable_device_mem(dev) || pci_request_region(dev, 0, "y2q-owned-h0"))
		return;
	pci_set_master(dev);
	b = pci_iomap(dev, 0, 4096);
	if (!b || dma_set_mask_and_coherent(&dev->dev, DMA_BIT_MASK(32)))
		return;
	canary = dmam_alloc_coherent(&dev->dev, PAGE_SIZE, &allocation, GFP_KERNEL);
	x->slot.list = dmam_alloc_coherent(&dev->dev, PAGE_SIZE, &x->slot.list_dma, GFP_KERNEL);
	x->slot.command = dmam_alloc_coherent(&dev->dev, PAGE_SIZE, &x->slot.command_dma, GFP_KERNEL);
	if (!canary || !x->slot.list || !x->slot.command)
		return;
	memset(canary, 0x5a, PAGE_SIZE);
	old = allocation + 1024;
	x->base = b;
	owned_fixture_base = b;
	owned_trial.version = 0x400; /* QEMU UFSHCI 4.0 */
	writel(1, b + REG_CONTROLLER_ENABLE);
	writel(UIC_CMD_DME_LINK_STARTUP, b + REG_UIC_COMMAND);
	writel(lower_32_bits(old), b + REG_UTP_TRANSFER_REQ_LIST_BASE_L);
	writel(upper_32_bits(old), b + REG_UTP_TRANSFER_REQ_LIST_BASE_H);
	writel(owned_fixture_mode == 3 ? 0 : 1, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	y2q_owned_once(&owned_trial, &y2q_report);
	/* Read-only test oracle. No rollback transport or DMA teardown in the guest. */
	dma_rmb();
	pr_info("Y2Q_OWNED_END run=%x hce=%x db=%x old=%d intact=%d return=%d version=%x\n",
		readl(b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP), readl(b + REG_CONTROLLER_ENABLE),
		readl(b + REG_UTP_TRANSFER_REQ_DOOR_BELL), swap_base(x, old),
		!memchr_inv(canary, 0x5a, PAGE_SIZE), owned_recovery_ready(&owned_trial),
		readl(b + REG_UFS_VERSION));
}

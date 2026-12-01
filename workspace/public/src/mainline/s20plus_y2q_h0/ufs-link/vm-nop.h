// SPDX-License-Identifier: GPL-2.0-only
/* The VM is the previous list owner. Keep the whole allocation and BAR
 * until the VM is destroyed, including after an uncertain completion. */
#include <linux/pci.h>

static void y2q_vm_attempt(void)
{
	struct pci_dev *pdev = pci_get_device(0x1b36, 0x0013, NULL);
	struct y2q_nop_slot s = {};
	void __iomem *base;
	u32 mode;

	y2q_report.state = "resource";
	if (!pdev || pdev->class != 0x010901 || pdev->driver ||
	    of_property_read_u32(of_root, "lab,y2q-nop", &mode) || mode > 3 ||
	    pci_enable_device_mem(pdev) || pci_request_region(pdev, 0, "y2q-nop-fixture"))
		return;
	pci_set_master(pdev);
	base = pci_iomap(pdev, 0, 4096);
	if (!base || dma_set_mask_and_coherent(&pdev->dev, DMA_BIT_MASK(32)))
		return;
	s.list = dmam_alloc_coherent(&pdev->dev, PAGE_SIZE, &s.list_dma, GFP_KERNEL);
	s.command = dmam_alloc_coherent(&pdev->dev, PAGE_SIZE, &s.command_dma, GFP_KERNEL);
	if (!s.list || !s.command)
		return;

	/* Fixture only: bring up the empty emulator and publish our own slot. */
	writel(1, base + REG_CONTROLLER_ENABLE);
	writel(UIC_CMD_DME_LINK_STARTUP, base + REG_UIC_COMMAND);
	writel(lower_32_bits(s.list_dma), base + REG_UTP_TRANSFER_REQ_LIST_BASE_L);
	writel(upper_32_bits(s.list_dma), base + REG_UTP_TRANSFER_REQ_LIST_BASE_H);
	writel(mode == 3 ? 0 : 1, base + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (mode == 2)
		s.list_dma += 1024;
	y2q_nop_once(base, mode == 1 ? NULL : &s, &y2q_report);
	pr_info("Y2Q_NOP_END run=%u doorbell=%u hce=%u\n",
		readl(base + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP),
		readl(base + REG_UTP_TRANSFER_REQ_DOOR_BELL), readl(base + REG_CONTROLLER_ENABLE));
}

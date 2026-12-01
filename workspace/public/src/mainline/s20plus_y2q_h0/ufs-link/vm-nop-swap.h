// SPDX-License-Identifier: GPL-2.0-only
/* VM-only PCI harness. All buffers and the BAR stay live for the VM lifetime. */
#include <linux/pci.h>
static void y2q_vm_attempt(void)
{
	struct pci_dev *pdev = pci_get_device(0x1b36, 0x0013, NULL);
	struct y2q_swap x = {};
	dma_addr_t original;
	u8 *old;
	u32 mode;
	void __iomem *b;

	y2q_report.state = "resource";
	if (!pdev || pdev->class != 0x010901 || pdev->driver ||
	    of_property_read_u32(of_root, "lab,y2q-nop", &mode) || mode > 2 ||
	    pci_enable_device_mem(pdev) || pci_request_region(pdev, 0, "y2q-swap-fixture"))
		return;
	pci_set_master(pdev);
	b = pci_iomap(pdev, 0, 4096);
	if (!b || dma_set_mask_and_coherent(&pdev->dev, DMA_BIT_MASK(32)))
		return;
	old = dmam_alloc_coherent(&pdev->dev, PAGE_SIZE, &original, GFP_KERNEL);
	x.slot.list = dmam_alloc_coherent(&pdev->dev, PAGE_SIZE, &x.slot.list_dma, GFP_KERNEL);
	x.slot.command = dmam_alloc_coherent(&pdev->dev, PAGE_SIZE, &x.slot.command_dma, GFP_KERNEL);
	if (!old || !x.slot.list || !x.slot.command)
		return;
	memset(old, 0x5a, PAGE_SIZE);
	x.base = b;
	x.original = original;
	writel(1, b + REG_CONTROLLER_ENABLE);
	writel(UIC_CMD_DME_LINK_STARTUP, b + REG_UIC_COMMAND);
	writel(lower_32_bits(original), b + REG_UTP_TRANSFER_REQ_LIST_BASE_L);
	writel(upper_32_bits(original), b + REG_UTP_TRANSFER_REQ_LIST_BASE_H);
	writel(mode == 2 ? 0 : 1, b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
	if (mode == 1)
		x.original = x.slot.command_dma;
	pr_info("Y2Q_SWAP_BEGIN run=%x hce=%x hcs=%x is=%x cnr=%x\n",
		readl(b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP), readl(b + REG_CONTROLLER_ENABLE),
		readl(b + REG_CONTROLLER_STATUS), readl(b + REG_INTERRUPT_STATUS), readl(b + 0x64));
	y2q_swap_once(&x, &y2q_report);
	dma_rmb();
	pr_info("Y2Q_SWAP_END run=%x hce=%x hcs=%x is=%x cnr=%x db=%x original=%d intact=%d\n",
		readl(b + REG_UTP_TRANSFER_REQ_LIST_RUN_STOP), readl(b + REG_CONTROLLER_ENABLE),
		readl(b + REG_CONTROLLER_STATUS), readl(b + REG_INTERRUPT_STATUS), readl(b + 0x64),
		readl(b + REG_UTP_TRANSFER_REQ_DOOR_BELL), swap_base(&x, original),
		!memchr_inv(old, 0x5a, PAGE_SIZE));
}

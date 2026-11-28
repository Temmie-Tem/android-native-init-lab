// SPDX-License-Identifier: GPL-2.0-only
/* Only compiled by the QEMU harness, in place of platform selection on virt. */
#include <linux/pci.h>
/* The optional VM-only fault injects one pre-completion UIC_ERROR sample.
 * The completion, result and after-HCS still come from the QEMU controller. */
static bool y2q_vm_inject, y2q_vm_pending;

static u32 y2q_vm_read(void *ctx, unsigned int reg)
{
	if (reg == REG_INTERRUPT_STATUS && y2q_vm_pending) {
		y2q_vm_pending = false;
		return UIC_ERROR;
	}
	return y2q_read(ctx, reg);
}

static void y2q_vm_write(void *ctx, unsigned int reg, u32 value)
{
	y2q_write(ctx, reg, value);
	if (reg == REG_UIC_COMMAND)
		y2q_vm_pending = y2q_vm_inject;
}

static void y2q_vm_attempt(void)
{
	struct pci_dev *dev = pci_get_device(0x1b36, 0x0013, NULL);
	void __iomem *base;
	y2q_report.state = "no-controller";
	if (!dev)
		return;
	y2q_report.state = "resource";
	if (dev->class != 0x010901 || dev->driver || pci_enable_device_mem(dev))
		goto put;
	if (pci_request_region(dev, 0, "y2q-vm-ufs"))
		goto disable;
	base = pci_iomap(dev, 0, 4096);
	if (base) {
		struct y2q_hci io = {base, y2q_vm_read, y2q_vm_write, y2q_pause};

		/* QEMU's fresh, media-free HCI needs HCE; the phone backend never writes it. */
		if (readl(base + REG_CONTROLLER_ENABLE) == 0)
			writel(1, base + REG_CONTROLLER_ENABLE);
		y2q_vm_inject = of_machine_is_compatible("lab,y2q-uic-fault");
		y2q_link_once(&io, &y2q_report);
		pci_iounmap(dev, base);
	}
	pci_release_region(dev, 0);
disable:
	pci_disable_device(dev);
put:
	pci_dev_put(dev);
}

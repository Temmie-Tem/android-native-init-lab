// SPDX-License-Identifier: GPL-2.0-only
/* Virtual hardware only. The guest executes the production y2q_link_once(). */
#include <linux/pci.h>
enum {
	GET_NORMAL, GET_STICKY, GET_TIMEOUT, GET_REJECT, GET_ERROR,
	GET_RUN_CHANGE, GET_WAKE_FIRST, GET_H8_EXIT, GET_LATE_FAIL,
	GET_PREISSUE, GET_DELAYED, GET_NATIVE,
};
struct y2q_get_bank {
	u32 reg[0xa0 / 4], values[7], fault, issued, pending;
	void __iomem *pci;
};

static bool y2q_vm_mailbox(unsigned int reg)
{
	return reg == REG_INTERRUPT_STATUS ||
		(reg >= REG_UIC_COMMAND && reg <= REG_UIC_COMMAND_ARG_3);
}

static u32 y2q_vm_get_read(void *ctx, unsigned int reg)
{
	struct y2q_get_bank *b = ctx;
	u32 value;

	if (reg == REG_INTERRUPT_STATUS && b->pending && --b->pending == 0)
		b->reg[reg / 4] = UIC_COMMAND_COMPL;
	value = b->pci && y2q_vm_mailbox(reg) ? readl(b->pci + reg) : b->reg[reg / 4];
	if (reg == REG_INTERRUPT_STATUS)
		pr_info("GET_IS %08x\n", value);
	return value;
}

static void y2q_vm_get_write(void *ctx, unsigned int reg, u32 v)
{
	struct y2q_get_bank *b = ctx;
	u32 *w = b->reg;
	u32 idx = b->issued;

	pr_info("GET_WRITE %02x %08x\n", reg, v);
	if (!y2q_vm_mailbox(reg) || (reg == REG_INTERRUPT_STATUS && v != UIC_COMMAND_COMPL) ||
	    (reg == REG_UIC_COMMAND && (v != UIC_CMD_DME_GET || idx >= 7)))
		panic("unexpected virtual GET access");
	if (b->pci) {
		writel(v, b->pci + reg);
		return;
	}
	if (reg == REG_INTERRUPT_STATUS) {
		if (b->fault != GET_STICKY)
			w[reg / 4] &= ~v;
		return;
	}
	w[reg / 4] = v;
	if (reg == REG_UIC_COMMAND_ARG_3 && b->fault == GET_PREISSUE)
		w[REG_INTERRUPT_STATUS / 4] |= UIC_COMMAND_COMPL;
	if (reg != REG_UIC_COMMAND)
		return;
	b->issued++;
	w[REG_UIC_COMMAND_ARG_3 / 4] = b->values[idx];
	if (b->fault == GET_WAKE_FIRST && (idx == 0 || idx == 6))
		w[REG_UIC_COMMAND_ARG_3 / 4] = 4; /* GET perturbed TX0 before sampling */
	if (b->fault == GET_TIMEOUT)
		return;
	if (b->fault == GET_DELAYED)
		b->pending = 3;
	else
		w[REG_INTERRUPT_STATUS / 4] |= UIC_COMMAND_COMPL;
	if (b->fault == GET_REJECT || (b->fault == GET_LATE_FAIL && idx == 6))
		w[REG_UIC_COMMAND_ARG_2 / 4] = 1;
	if (b->fault == GET_ERROR)
		w[REG_INTERRUPT_STATUS / 4] |= UIC_ERROR;
	if (b->fault == GET_H8_EXIT)
		w[REG_INTERRUPT_STATUS / 4] |= UIC_HIBERNATE_EXIT;
	if (b->fault == GET_RUN_CHANGE)
		w[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = 0;
}

static void y2q_vm_attempt(void)
{
	struct y2q_get_bank b = {};
	struct y2q_hci io = { &b, y2q_vm_get_read, y2q_vm_get_write, y2q_pause };
	struct pci_dev *dev;
	u32 a[12];

	y2q_report.state = "no-controller";
	if (of_property_read_u32_array(of_root, "lab,y2q-local-get", a, ARRAY_SIZE(a)))
		return;
	memcpy(b.values, a, sizeof(b.values));
	b.fault = a[7];
	b.reg[REG_CONTROLLER_ENABLE / 4] = 1;
	b.reg[REG_CONTROLLER_STATUS / 4] = 0x10f;
	b.reg[REG_UTP_TRANSFER_REQ_LIST_RUN_STOP / 4] = a[8];
	b.reg[REG_AUTO_HIBERNATE_IDLE_TIMER / 4] = a[9];
	b.reg[REG_INTERRUPT_STATUS / 4] = a[10];
	b.reg[REG_UTP_TRANSFER_REQ_DOOR_BELL / 4] = a[11];
	if (b.fault != GET_NATIVE) {
		y2q_link_once(&io, &y2q_report);
		return;
	}
	/* Only the admission registers are synthetic here. Real QEMU handles
	 * IS, arguments and command. No LUs or disk images are attached. */
	dev = pci_get_device(0x1b36, 0x0013, NULL);
	if (!dev)
		return;
	y2q_report.state = "resource";
	if (dev->class == 0x010901 && !dev->driver && !pci_enable_device_mem(dev)) {
		if (!pci_request_region(dev, 0, "y2q-vm-get")) {
			b.pci = pci_iomap(dev, 0, 4096);
			if (b.pci) {
				writel(1, b.pci + REG_CONTROLLER_ENABLE); /* fixture initialization */
				y2q_link_once(&io, &y2q_report);
				pci_iounmap(dev, b.pci);
			}
			pci_release_region(dev, 0);
		}
		pci_disable_device(dev);
	}
	pci_dev_put(dev);
}

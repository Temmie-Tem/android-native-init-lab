"""Apply after the pinned RC0 reservation and QMP patches."""
from pathlib import Path
import shutil
HERE=Path(__file__).resolve().parent

def host(root, model):
    # Read the existing consumer's own enable GPIO without claiming it twice.
    core=root/'drivers/regulator/core.c'
    marker='EXPORT_SYMBOL_GPL(regulator_is_enabled);'
    core.write_text(core.read_text().replace(marker,marker+'''

int y2q_switch_level(struct regulator *reg);
int y2q_switch_level(struct regulator *reg)
{
	struct regulator_enable_gpio *pin = reg->rdev->ena_pin;

	return pin ? gpiod_get_value_cansleep(pin->gpiod) : -ENODEV;
}
'''))
    dw=root/'drivers/pci/controller/dwc'
    path=dw/'pcie-qcom.c'
    s=path.read_text().replace('#include "y2q-id.inc"', '#include "station.inc"')
    s=s.replace('samsung,y2q-rc0-id-only','samsung,y2q-station').replace('id_only','station_dt')
    # The controller still owns PHY and PERST. The enabled port is PCI topology.
    s=s.replace('pp->ops = &qcom_pcie_dw_ops;', 'pp->ops = &station_ops;')
    s=s.replace('ret = qcom_pcie_parse_ports(pcie);','''pcie->reset = devm_gpiod_get(dev, "perst", GPIOD_OUT_HIGH);
	if (IS_ERR(pcie->reset)) {
		ret = PTR_ERR(pcie->reset);
		goto err_pm_runtime_put;
	}
	ret = -ENODEV;''')
    s=s.replace('ret = y2q_rc0(pcie);','''WRITE_ONCE(station, pcie);
	ret = dw_pcie_host_init(pp);
	if (!ret || powered)
		return ret;''')
    s=s.replace('static int qcom_pcie_parse_ports(', 'static int __maybe_unused qcom_pcie_parse_ports(')
    s=s.replace('struct dw_pcie_host_ops qcom_pcie_dw_ops =','struct dw_pcie_host_ops qcom_pcie_dw_ops __maybe_unused =')
    assert 'y2q_rc0(' not in s
    path.write_text(s)
    steps=(HERE.parent/'rc0-ssh/steps.inc').read_text().split('/* Do not train twice')[0]
    steps=steps[:steps.index('static const char * const y2q_steps')] + steps[steps.index('static atomic_t'):]
    (dw/'steps.inc').write_text(steps.replace('static DECLARE_COMPLETION(y2q_request);',''))
    shutil.copyfile(HERE/'temp.inc',dw/'temp.inc')
    station=(HERE/'station.inc').read_text()
    if model:
        station=station.replace('static int station_start(void)','static int __maybe_unused board_start(void)')
        station=station.replace('static int station_stop(bool retry)','static int __maybe_unused board_stop(bool retry)')
        station=station.replace('static int station_again(void)','static int __maybe_unused board_again(void)')
        station=station.replace('static ssize_t station_show','''/* The generic virt root port enumerates early. Defer the driver until attach. */
static int station_start(void)
{
	struct pci_dev *ep;
	int ret;

	if (of_property_present(of_root, "lab,station-hang"))
		for (;;)
			schedule_timeout_uninterruptible(MAX_SCHEDULE_TIMEOUT);
	ep = pci_get_device(0x14e4, 0x4475, NULL);
	if (!ep)
		return -ENODEV;
	ret = device_attach(&ep->dev);
	pci_dev_put(ep);
	return ret == 1 ? 0 : ret ?: -ENODEV;
}
static int station_stop(bool retry)
{
	int ret = y2q_radio_state(true);

	if (ret || !retry)
		return ret;
	if (of_property_present(of_root, "lab,off-fail"))
		return -EIO;
	cold_ep = pci_get_device(0x14e4, 0x4475, NULL);
	return cold_ep ? pci_reset_function(cold_ep) : -ENODEV;
}
static int station_again(void)
{
	int ret = y2q_reprobe(cold_ep);

	pci_dev_put(cold_ep);
	cold_ep = NULL;
	return ret;
}
static ssize_t station_show''')
    (dw/'station.inc').write_text(station)

def mock_dma(root):
    # No Qualcomm SMMU or PARF exists in virt. Keep this substitution out of the board.
    path=root/'drivers/net/wireless/broadcom/brcm80211/brcmfmac/pcie.c'
    s=path.read_text()
    s=s[:s.index('static int y2q_domain(')] + '''static int y2q_domain(struct pci_dev *pdev)
{
	extern bool y2q_station_spent(void);

	if (!y2q_station_spent())
		return -ENODEV;
	return dma_set_mask_and_coherent(&pdev->dev, DMA_BIT_MASK(32));
}

static int y2q_master(struct pci_dev *pdev)
{
	pci_set_master(pdev);
	pr_info("Y2Q model_dma=1\\n");
	return 0;
}

''' +s[s.index('static void brcmf_pcie_setup(struct device *dev, int ret,'):]
    path.write_text(s)

    msg=path.parent/'msgbuf.c'
    msg.write_text('#include <linux/of.h>\n'+msg.read_text().replace('brcmf_msgbuf_rxbuf_ioctlresp_post(msgbuf);\n\n\tif (drvr->bus_if->chip',
        'if (!of_property_present(of_root, "lab,zero-replies"))\n\t\tbrcmf_msgbuf_rxbuf_ioctlresp_post(msgbuf);\n\n\tif (drvr->bus_if->chip'))
    # The direct reset skips the normal printk shutdown flush. Drain the
    # model serial console after the timed store, solely to measure it.
    reboot=root/'kernel/reboot.c'
    anchor='\t\tmachine_restart(cmd);'
    s=reboot.read_text()
    assert s.count(anchor)==1
    reboot.write_text(s.replace(anchor,'\t\tpr_flush(100, false);\n'+anchor))

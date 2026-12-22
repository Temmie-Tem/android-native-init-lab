"""Replay fixed sysfs and inventory fixtures. Never spawn adb or consult live sysfs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

import stock

# P319 inventory shape and Type-C fields, with private identifiers removed.
INVENTORY = """List of devices attached
other recovery model:SM_A908N transport_id:1
target device model:SM_S906N transport_id:2
"""
PORT = {"power_role": "source [sink]", "data_role": "host [device]",
        "power_operation_mode": "1.5A"}
# Retained NCM station fields and descriptor fixture, not a Nexi observation.
USB = {"idVendor": "1d6b", "idProduct": "0104", "bcdDevice": "0100", "speed": "480"}
INTERFACE = {"bInterfaceClass": "02", "bInterfaceSubClass": "0d", "bInterfaceProtocol": "00"}
NCM = "USB 1d6b:0104 bcdDevice=0100 USB_Mbps=480\n  interface=02/0d/00 driver=cdc_ncm\n"


class Tools(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[4] / "private/scratch"
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def record(self, name, fields):
        path = self.root / name
        path.mkdir(parents=True, exist_ok=True)
        for key, value in fields.items():
            (path / key).write_text(value + "\n")
        return path

    def replay(self, script):
        # Require a fixture path even if the tool's default changes.
        self.assertIn('cd "${1:-/sys}"', script)
        script = script.replace('${1:-/sys}', '${1:?}')
        self.assertNotIn("/sys", script)
        result = subprocess.run(["sh", "-s", "--", str(self.root)], input=script,
                                text=True, capture_output=True, check=True, timeout=5)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def ncm(self):
        dev = self.record("bus/usb/devices/1-1", dict(USB, serial="PRIVATE", product="PRIVATE"))
        ctrl = self.record(dev / "1-1:1.0", INTERFACE)
        (ctrl / "driver").symlink_to("../../drivers/cdc_ncm")
        net = self.record(ctrl / "net/PRIVATE", {"address": "PRIVATE"})
        (self.root / "class/net").mkdir(parents=True)
        (self.root / "class/net/PRIVATE").symlink_to(net)
        return net

    def test_pc_link_and_privacy(self):
        # Fixed format control for the shop's quoted link rate.
        self.record(self.ncm(), {"carrier": "1", "speed": "1000", "duplex": "full"})
        self.assertEqual(self.replay(stock.USB), NCM + "    carrier=1 link_Mbps=1000 duplex=full\n")

    def test_pc_missing_link_and_driver(self):
        self.ncm()
        self.record("bus/usb/devices/1-1/1-1:1.1",
                    dict(bInterfaceClass="0a", bInterfaceSubClass="00", bInterfaceProtocol="01"))
        self.assertEqual(self.replay(stock.USB), NCM + "    carrier=? link_Mbps=? duplex=?\n"
                         "  interface=0a/00/01 driver=?\n")

    def test_pc_no_usb_device(self):
        self.assertEqual(self.replay(stock.USB), "")

    def test_stock_selected_transport(self):
        self.ncm()
        self.record("class/typec/port0", PORT)
        self.record("class/typec/port0-partner", {"identity": "PRIVATE"})
        self.record("class/usb_role/PRIVATE", {"role": "device"})
        calls = []

        def fixture(*args, script=None):
            calls.append(args)
            return INVENTORY if script is None else self.replay(script)

        output = stock.collect("SM-S906N", fixture)
        self.assertEqual(calls, [("devices", "-l"), ("-t", "2", "shell", "-T", "sh", "-s")])
        self.assertEqual(output, NCM + "    carrier=? link_Mbps=? duplex=?\n"
                         "typec power_role=source [sink] data_role=host [device] "
                         "power_operation_mode=1.5A partner=present\nusb_role=device\n"
                         "otg online=?\nmax77705-otg online=?\nusb online=?\nac online=?\n"
                         "battery status=? current_now=?\nbattery status=? current_now=?\n")

    def test_two_possible_targets_refuse_before_shell(self):
        for inventory in (INVENTORY.replace("recovery model:SM_A908N", "device model:SM-S906N"),
                          INVENTORY.replace("SM_A908N", "SM_S906N"),
                          INVENTORY.replace("SM_A908N", "unknown"),
                          INVENTORY.replace("model:SM_A908N", "")):
            with self.subTest(inventory=inventory):
                def inventory_only(*args, script=None):
                    self.assertEqual((args, script), (("devices", "-l"), None))
                    return inventory
                with self.assertRaises(ValueError):
                    stock.collect("SM-S906N", inventory_only)

    def test_inexact_or_unusable_inventory(self):
        for inventory in ("", INVENTORY.replace("SM_S906N", "SM_S906N_extra"),
                          INVENTORY.replace("device model", "offline model"),
                          INVENTORY.replace("transport_id:2", ""),
                          INVENTORY.replace("transport_id:2", "transport_id:1")):
            with self.subTest(inventory=inventory), self.assertRaises(ValueError):
                stock.select_transport(inventory, "SM-S906N")

    def test_model_binding(self):
        self.assertEqual(stock.select_transport(INVENTORY, "SM_S906N"), "2")
        for model in ("SM", "SM-S906", "SM-A908N", ""):
            with self.subTest(model=model), self.assertRaises(ValueError):
                stock.select_transport(INVENTORY, model)


if __name__ == "__main__":
    unittest.main()

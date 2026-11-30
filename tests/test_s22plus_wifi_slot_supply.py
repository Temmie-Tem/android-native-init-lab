import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPORTER = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/slot-supply"


@unittest.skipUnless(shutil.which("busybox"), "BusyBox is required")
class SlotSupply(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        tree = self.root / "sys/firmware/devicetree/base"
        self.gate = tree / "wifi-lab-enable"
        self.port = tree / "soc@0/pcie@1c00000/pcie@0"
        self.devices = self.root / "sys/bus/platform/devices"
        self.slot = self.devices / "fixture-pcie:pcie@0"
        self.driver = self.devices.parent / "drivers/pci-pwrctrl-slot"
        self.rail = self.root / "sys/class/regulator/regulator.5"
        for node in (self.gate, self.port, self.slot, self.driver, self.rail / "device"):
            node.mkdir(parents=True)
        (self.port / "lab,wl-enable-supply").write_bytes(b"\0\0\0\x11")
        (self.gate / "phandle").write_bytes(b"\0\0\0\x11")
        (self.slot / "of_node").symlink_to(self.port)
        (self.slot / "driver").symlink_to(self.driver)
        (self.rail / "device/of_node").symlink_to(self.gate)
        (self.rail / "name").write_text("lab-wlan-enable\n")
        (self.rail / "num_users").write_text("1\n")
        self.link = self.rail / (self.slot.name + "-lab,wl-enable")
        self.link.symlink_to(self.slot)

    def report(self, fail=""):
        shell = self.root / "busybox"
        shell.write_text(
            '#!/bin/sh\n'
            'case "$FAIL/$1" in ls/ls) echo status; exit 1;; '
            'count/cat) case "$2" in */num_users) echo 1; exit 1;; esac;; esac\n'
            f'exec {shlex.quote(shutil.which("busybox"))} "$@"\n'
        )
        shell.chmod(0o755)
        script = REPORTER.read_text().replace("b=/bin/busybox", f"b={shlex.quote(str(shell))}")
        script = script.replace("/sys/", str(self.root / "sys") + "/")
        result = subprocess.run(
            ["sh"], input=script, env=dict(os.environ, FAIL=fail), text=True, capture_output=True, check=True
        )
        prefix, *fields = result.stdout.split()
        self.assertEqual(prefix, "WLAN_SLOT")
        return dict(field.split("=") for field in fields)

    def test_identity_and_aggregate_count_are_independent(self):
        self.assertEqual(self.report(), dict(dt_status="implicit_ok", gate_ref="match", slot_driver="linked",
                                             slot_link_on_gate="seen", gate_users="positive"))
        self.link.unlink()
        self.link.symlink_to(self.gate)
        (self.port / "lab,wl-enable-supply").write_bytes(b"\0\0\0\x12")
        found = self.report()
        self.assertEqual((found["gate_ref"], found["slot_link_on_gate"], found["gate_users"]),
                         ("different", "not_seen", "positive"))

    def test_read_errors_do_not_imply_absence_or_positive_count(self):
        (self.port / "lab,wl-enable-supply").unlink()
        self.assertEqual(self.report()["gate_ref"], "absent")
        failed = self.report("ls")
        self.assertEqual((failed["dt_status"], failed["gate_ref"]), ("unobserved", "unobserved"))
        self.assertEqual(self.report("count")["gate_users"], "unobserved")

    def test_single_cell_and_explicit_status(self):
        (self.port / "status").write_bytes(b"disabled\0")
        (self.port / "lab,wl-enable-supply").write_bytes(b"\x11")
        (self.rail / "num_users").write_text("0\n")
        observed = self.report()
        self.assertEqual((observed["dt_status"], observed["gate_ref"], observed["gate_users"]),
                         ("disabled", "unobserved", "zero"))

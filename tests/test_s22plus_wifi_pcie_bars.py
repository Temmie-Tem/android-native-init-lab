"""The RC0 report reads BAR metadata from the PCI resource table."""

import subprocess
import tempfile
import unittest
from pathlib import Path


SOURCE = (Path(__file__).resolve().parents[1] / "workspace/public/src/mainline"
          / "s22plus_wifi_h0/rc0_report/pcie-bars.c")


class BarObservationTest(unittest.TestCase):
    def test_observed_zero_unavailable_and_invalid_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            helper = root / "pcie-bars"
            table = root / "resource"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", SOURCE, "-o", helper],
                           check=True)

            def observe():
                return subprocess.check_output([helper, table], text=True).strip()

            zero = "0x0 0x0 0x0\n"
            regs = "0x0000000100000000 0x000000010000ffff 0x0000000000140204\n"
            radio = "0x0000000000400000 0x00000000007fffff 0x0000000000140204\n"
            self.assertEqual(observe(), "PCIE_BARS bar0=unmeasured bar2=unmeasured")
            for data, expected in [
                (regs + zero + radio, "bar0=memory_65536 bar2=memory_4194304"),
                (zero * 3, "bar0=zero_record bar2=zero_record"),
                (regs + zero, "bar0=memory_65536 bar2=unmeasured"),
                (regs + zero + radio.rstrip(), "bar0=memory_65536 bar2=unmeasured"),
            ]:
                with self.subTest(expected=expected, data=data):
                    table.write_text(data)
                    self.assertEqual(observe(), "PCIE_BARS " + expected)
            for invalid in [
                "0x0 0xffff 0x200", "0x200 0x100 0x200", "0x100 0x1ff 0x100",
                "0x100 0x1ff 0x20000200", "0x100 0x1ff 0x10000200",
                "0x100 0x10000000000000000 0x200", "-0x1 0x1ff 0x200",
                "0x100 0x1ff 0x200 extra",
            ]:
                with self.subTest(invalid=invalid):
                    table.write_text(regs + zero + invalid + "\n")
                    self.assertEqual(observe(), "PCIE_BARS bar0=memory_65536 bar2=unmeasured")

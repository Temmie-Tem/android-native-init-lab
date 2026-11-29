"""A short PCI config read must not become an observed clear FLR bit."""

import struct
import subprocess
import tempfile
import unittest
from pathlib import Path


SOURCE = (Path(__file__).resolve().parents[1] / "workspace/public/src/mainline"
          / "s22plus_wifi_h0/rc0_report/pcie-flr.c")


class FlrObservationTest(unittest.TestCase):
    def test_standard_capability_list_and_incomplete_reads(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            helper = root / "pcie-flr"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", SOURCE, "-o", helper],
                           check=True)
            config = root / "config"
            for offset in (0xac, 0xb0):
                data = bytearray(256)
                struct.pack_into("<HH", data, 0, 0x14e4, 0x4441)
                data[6] = 0x10
                data[0x34] = 0x40
                data[0x40:0x42] = bytes((0x05, offset))
                data[offset:offset + 4] = bytes((0x10, 0, 2, 0))
                for word, length, expected in [
                    (1 << 28, 256, "present"),
                    (0, 256, "absent"),
                    (0, offset + 7, "unmeasured"),
                    (1 << 28, 64, "unmeasured"),
                    (0xffffffff, 256, "unmeasured"),
                ]:
                    with self.subTest(offset=offset, word=word, length=length):
                        struct.pack_into("<I", data, offset + 4, word)
                        config.write_bytes(data[:length])
                        output = subprocess.check_output([helper, config], text=True)
                        self.assertEqual(output.strip(), expected)


if __name__ == "__main__":
    unittest.main()

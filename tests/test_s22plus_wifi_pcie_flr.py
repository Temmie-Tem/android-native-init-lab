"""Read-only PCI capability observations for a selected RC0 function."""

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

    def test_link_word_requires_the_expected_function_and_complete_field(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            helper = root / "observe-capability"
            config = root / "config"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", SOURCE, "-o", helper],
                           check=True)
            for bridge in (False, True):
                args = ["--root-link-status", "17cb:0110"] if bridge else ["--link-status"]
                data = bytearray(256)
                vendor, device = (0x17cb, 0x0110) if bridge else (0x14e4, 0x4441)
                struct.pack_into("<HH", data, 0, vendor, device)
                data[6] = 0x10
                data[0x0e] = 1 if bridge else 0
                data[0x34] = 0x40
                data[0x40:0x42] = bytes((0x05, 0xac))
                data[0xac:0xb0] = bytes((0x10, 0, 0x42 if bridge else 0x02, 0))

                def check(contents, want):
                    config.write_bytes(contents)
                    result = subprocess.check_output([helper, *args, config], text=True)
                    self.assertEqual(result.strip(), want)

                for word, speed, width in [(0x0012, 2, 1), (0x0821, 1, 2), (0, 0, 0)]:
                    struct.pack_into("<H", data, 0xbe, word)
                    expected = f"word=0x{word:04x} speed_code={speed} width={width}"
                    if bridge:
                        expected += f" training_bit={int(bool(word & 0x0800))}"
                    with self.subTest(bridge=bridge, word=word):
                        check(data, expected)
                check(data[:0xbf], "unmeasured")
                for offset, value in [(0, 0xff), (0x0e, data[0x0e] ^ 1),
                                      (0xae, data[0xae] ^ 0x40), (0xad, 0xbc)]:
                    altered = data.copy()
                    altered[offset] = value
                    with self.subTest(bridge=bridge, offset=offset):
                        check(altered, "unmeasured")
                struct.pack_into("<H", data, 0xbe, 0xffff)
                check(data, "unmeasured")

                args = ["--root-link-power", "17cb:0110"] if bridge else ["--link-power"]
                for control, status in [(0x0142, 0x1012), (0x0140, 0x1012), (0, 0)]:
                    struct.pack_into("<HH", data, 0xbc, control, status)
                    check(data, f"control=0x{control:04x} status=0x{status:04x} "
                                f"aspm={control & 3} common_clock={int(bool(control & 64))} "
                                f"slot_clock={int(bool(status & 4096))}")
                check(data[:0xbf], "unmeasured")
                for control, status in [(0xffff, 0x1012), (0x0042, 0xffff)]:
                    struct.pack_into("<HH", data, 0xbc, control, status)
                    check(data, "unmeasured")
                struct.pack_into("<HH", data, 0xbc, 2, 0x1012)
                for offset, value in [(0, 0xff), (0x0e, data[0x0e] ^ 1),
                                      (0xae, data[0xae] ^ 0x40), (0xad, 0xbf)]:
                    altered = data.copy()
                    altered[offset] = value
                    check(altered, "unmeasured")


if __name__ == "__main__":
    unittest.main()

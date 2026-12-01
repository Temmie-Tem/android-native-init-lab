"""Check each possible first-nonzero register, including simultaneous busy conditions."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import build_ufs_busy_h0 as build
import ufs_busy_wire as wire


class BusyReport(unittest.TestCase):
    def setUp(self):
        self.serial = "y2q-" + "c"*32
        self.nonce, _ = wire.request(self.serial)
        self.prefix = b"\nY2Q7 R " + self.serial[4:].encode() + b" " + self.nonce + b" "

    def decode(self, payload):
        return wire.response(self.prefix + payload, self.serial, self.nonce)

    def test_all_register_masks_and_legacy_states(self):
        labels = ["IE", "UTRLDBR", "UTMRLDBR", "UTRLRSR", "UTMRLRSR"]
        values = [0x80000001, 0xfedcba98, 0x80000000, 1, 0xffffffff]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            kernel = out / "kernel"
            kernel.mkdir()
            shutil.copyfile(SRC/"ufs-link/link.h", kernel/"y2q-link.h")
            shutil.copyfile(SRC/"ufs-link/kernel.h", kernel/"y2q-ufs.h")
            build.apply_busy_report(out)
            shutil.copyfile(kernel/"y2q-link.h", out/"link.h")
            source = (kernel/"y2q-ufs.h").read_text()
            warm = source[source.index("static void y2q_warm_link("):source.index("static void y2q_board_attempt(")]
            (out/"warm.inc").write_text(warm)
            exe = out/"trial"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", "-DY2Q_TEST_BUSY_REPORT", "-I", out,
                            HERE/"s20plus_ufs_link_fixture.c", "-o", exe], check=True)
            for mask in range(32):
                with self.subTest(mask=mask):
                    report = self.decode(subprocess.check_output([exe, "mask", str(mask)]))
                    if mask == 0:
                        self.assertEqual(report, dict(state="linked",sent=1,before=8,interrupt=0x400,code=0,after=15))
                    else:
                        i = (mask & -mask).bit_length() - 1
                        self.assertEqual(report, dict(state="busy", sent=0, before=0, interrupt=0, code=0, after=0,
                                                      busy_register=labels[i], busy_value=values[i]))
            for case in ["resource", "pm", "domain", "rail", "clocks", "map", "version", "hce-off", "present",
                         "hcs-error", "not-ready", "stale", "error", "timeout", "result", "hcs-after", "no-device",
                         "linked-with-uic-error", "delayed-uic", "uic-timeout", "uic-result"]:
                payload = subprocess.check_output([exe, case])
                self.assertEqual(self.decode(payload), wire.link.response(self.prefix+payload, self.serial, self.nonce))

    def test_rejects_inconsistent_or_uncorrelated_report(self):
        body = b"busy 0 00000000 00000000 00 00000000"
        detail = b" busy=UTMRLDBR:80000000\n"
        good = self.prefix + body + detail
        for bad in (self.prefix+body+b"\n", good[:-1], good+good, good.replace(b"80000000", b"00000000"),
                    good.replace(b"80000000", b"100000000"), good.replace(b"80000000", b"8000000"),
                    good.replace(b"UTMRLDBR", b"BAD"), good.replace(b"busy 0", b"busy 1"),
                    good.replace(b"busy 0", b"power 0"), good.replace(b"00000000 ", b"00000008 ", 1),
                    good.replace(self.nonce, b"z"*32), good.replace(self.serial[4:].encode(), b"b"*32),
                    good[:-1] + detail):
            with self.subTest(frame=bad), self.assertRaises(ValueError):
                wire.response(bad, self.serial, self.nonce)


if __name__ == "__main__":
    unittest.main()

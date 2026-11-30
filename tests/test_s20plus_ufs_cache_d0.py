"""Exercise the fixed cached UFS D0 without opening an ADB endpoint."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace/public/src/scripts/revalidation"))
import s20plus_g986n_ufs_cache_d0 as cache
import test_s20plus_g986n_attended_root_health_d0 as health_fixtures


def od(data):
    return subprocess.check_output(["od", "-An", "-v", "-tx1"], input=data)


class CacheFacts(unittest.TestCase):
    def setUp(self):
        self.health = health_fixtures.S20PlusG986NAttendedRootHealthD0Tests()
        self.data = b"".join(od(v) for v in (b"4\n", b"01ce\n", b"1234abcd\n", bytes.fromhex("0000016400020001")))

        self.data += od(b"DEMO-UFS-MODEL  \n").replace(b"\n", b" ") + b"\n"
        self.data += b"hba->ufs_version = 0x210\n"
        self.data += b"UFS current power mode [RX, TX]:gear=[1,1], lane=[2,2], pwr=[FASTAUTO MODE,FASTAUTO MODE], rate = B\n"

    def test_exact_format(self):
        facts = cache.decode(self.data)
        self.assertEqual(facts["gear"], 4)
        self.assertEqual(facts["man_id"], 462)
        self.assertEqual(facts["capabilities"], 0x1234abcd)
        self.assertEqual(facts["dt_soc"], 0x20001)
        self.assertEqual(facts["lu0_model"], "DEMO-UFS-MODEL")
        self.assertEqual(facts["hci_version"], 0x210)
        self.assertEqual(facts["power_mode"]["lanes_tx"], 2)
        self.assertEqual(set(cache.decode(b"missing\n" * 7).values()), {None})
        for malformed in (self.data[:-1], self.data + b"missing\n", self.data.replace(od(b"4\n"), od(b"44\0")),
                          self.data.replace(od(b"01ce\n"), od(b"01ce\nX")),
                          self.data.replace(b"01 64", b"01 65"), self.data.replace(b" = B", b" = C"),
                          self.data.replace(b"0x210", b"0x210 garbage")):
            with self.assertRaises(ValueError):
                cache.decode(malformed)

    def test_fixed_transport(self):
        row = self.health.inventory().encode()
        snap = self.health.snapshot().encode()
        for changed in (False, True):
            results = iter([row, b"usb:3-2.1\n", snap,
                            self.health.snapshot(boot_id="aaaaaaaa-1111-2222-3333-444444444444").encode() if changed else snap,
                            row])
            with (patch.object(cache, "admit"), patch.object(cache.health.base, "tool_receipt", return_value=self.health.adb_receipt()),
                  patch.object(cache.health.base, "bounded_command", side_effect=lambda *args: (0, next(results), b"")),
                  patch.object(cache.io, "root_capture", return_value=("completed", 0, self.data, b"")) as root):
                counts = []
                evidence = Mock()
                if changed:
                    with self.assertRaisesRegex(ValueError, "boot changed"):
                        cache.collect({}, evidence, counts)
                else:
                    answer = cache.collect({}, evidence, counts)
                    self.assertEqual(answer["selected_s20plus_commands"], 4)
                    self.assertEqual(answer["other_target_commands"], 0)
                remote, timeout, limit = root.call_args.args
                self.assertEqual(remote[1:6], ["-s", "S20SERIAL", "shell", "su", "-c"])
                self.assertEqual((timeout, limit), (25, 512))
                evidence.publish_json.assert_called_once()


if __name__ == "__main__":
    unittest.main()

"""Producer geometry and bounded parser controls for S20+ OPP boot receipts."""
import hashlib
from pathlib import Path
import runpy
import struct
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "workspace/public/src/mainline/s20plus_y2q_h0/se0-opp-boot/reader.py"
reader = runpy.run_path(str(CODE), run_name="opp_retained_reader")
BB = ROOT / "workspace/private/analysis/s20plus-y2q-fdt-d0-20261123/busybox"
KEY = bytes(range(16))
OTHER = bytes(range(16, 32))
SIZE = 2097136


def mac(payload, key):
    return hashlib.blake2s(payload, key=key, digest_size=16).digest()


def window(key=KEY, damage_slot=False, damage_anchor=False, stage=8):
    epoch = bytes(range(32, 48))
    payload = b"TLEPOCH2" + key + epoch + bytes(24)
    anchor = payload + mac(payload, key)
    mark = (stage << 16) | 32767
    frame = struct.pack("<4s5I", b"Y2O1", 1, (1 << 7) | (1 << 8), (1 << 0) | (1 << 7),
                        (1 << 0) | (1 << 7), mark)
    result = frame + mac(frame, mac(epoch, key))
    return (anchor[:-1] + bytes([anchor[-1] ^ 1]) if damage_anchor else anchor) + (
        result[:-1] + bytes([result[-1] ^ 1]) if damage_slot else result) + bytes(40)


class OppReadbackTests(unittest.TestCase):
    def scan(self, *windows):
        if not BB.is_file():
            self.skipTest("original Android BusyBox fixture unavailable")
        self.assertEqual(hashlib.sha256(BB.read_bytes()).hexdigest(),
                         "4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651")
        data = b"\0" * 4089 + b"\0".join(windows)
        data = data.ljust(SIZE, b"\0")
        od = subprocess.check_output(["od", "-An", "-v", "-tx1"], input=data)
        output = subprocess.run(["qemu-aarch64", BB, "awk", "-v", f"key={KEY.hex()}",
                                 "-v", f"expected={SIZE}", reader["program"]()],
                                input=od, capture_output=True, timeout=15)
        return reader["parse"](output.returncode, output.stdout, output.stderr)

    def test_two_windows_are_separate_and_foreign_nonce_is_ignored(self):
        result = self.scan(window(), window(OTHER), window())
        self.assertEqual(result["windows"], 2)
        self.assertEqual([row["window"] for row in result["observations"]], [1, 2])
        for row in result["observations"]:
            self.assertEqual(row["last_stage"], "cx-vote")
            self.assertIsNone(row["last_result"])
            self.assertIn("provider", row["succeeded"])

    def test_torn_slot_and_changed_anchor_earn_no_checkpoint(self):
        result = self.scan(window(damage_slot=True), window(damage_anchor=True))
        self.assertEqual(result["state"], "anchor_only")
        self.assertEqual(result["torn_slots"], 1)
        self.assertEqual(result["rejected_anchors"], 1)
        self.assertEqual(result["observations"], [])

    def test_mac_valid_impossible_stage_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown checkpoint"):
            self.scan(window(stage=31))

    def test_prior_zero_only_milestone_cannot_have_failed(self):
        returned = (1 << 0) | (1 << 5)
        fields = struct.pack("<5I", 1, 1 << 17, returned, 1 << 0, (17 << 16) | 32767)
        with self.assertRaisesRegex(ValueError, "inconsistent checkpoint"):
            reader["sample"](fields.hex(), 0)

    def test_short_read_and_failure(self):
        self.assertEqual(reader["parse"](0, b"OB1,100,0,0,0\n", b"")["state"], "insufficient_bytes")
        self.assertEqual(reader["parse"](0, b"OB1,overflow\n", b"")["state"], "ambiguous")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            reader["parse"](4, b"OB1,2097136,0,0,0\n", b"")

    def test_exact_stock_reader_scope(self):
        shell = reader["shell"](KEY.hex(), "0" * 64)
        self.assertEqual(shell.count("same_boot || exit 4"), 2)
        self.assertIn("/proc/last_kmsg", shell)
        self.assertIn("-N 2097137", shell)
        self.assertIn(f"key={KEY.hex()}", shell)


if __name__ == "__main__":
    unittest.main()

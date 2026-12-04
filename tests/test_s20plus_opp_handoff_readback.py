"""Recover the two early stages independently of late RAM checkpoints."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "workspace/public/src/mainline/s20plus_y2q_h0/se0-opp-handoff"
reader = runpy.run_path(str(SOURCE / "reader.py"), run_name="opp_handoff_test_reader")
BB = ROOT / "workspace/private/analysis/s20plus-y2q-fdt-d0-20261123/busybox"
NONCE = bytes(range(16)).hex()
SIZE = 2097136


class OppHandoffReaderTests(unittest.TestCase):
    def scan(self, raw):
        if not BB.is_file():
            self.skipTest("original Android BusyBox fixture unavailable")
        self.assertEqual(hashlib.sha256(BB.read_bytes()).hexdigest(),
                         "4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651")
        snap = raw.ljust(SIZE, b"\0")
        rows = subprocess.check_output(["od", "-An", "-v", "-tx1"], input=snap)
        result = subprocess.run(["qemu-aarch64", BB, "awk", "-v", f"key={NONCE}",
                                 "-v", f"expected={SIZE}", reader["program"]()],
                                input=rows, capture_output=True, timeout=40)
        return reader["parse"](result.returncode, result.stdout, result.stderr)

    def test_recovers_entry_even_when_prebranch_and_late_window_are_absent(self):
        frames = reader["early_frames"](NONCE)
        # Straddle the stock od reader's batch boundary.
        result = self.scan(bytes(4093) + frames["primary-entry"])
        self.assertEqual(result["state"], "early_observed")
        self.assertEqual(result["early"], {"prebranch": 0, "primary-entry": 1})
        self.assertEqual(result["observations"], [])

    def test_wrong_build_and_torn_early_frame_are_ignored(self):
        pre = reader["early_frames"](NONCE)["prebranch"]
        other = reader["early_frames"]("ff" * 16)["primary-entry"]
        torn = pre[:-1] + bytes([pre[-1] ^ 1])
        result = self.scan(other + bytes(23) + torn)
        self.assertEqual(result["state"], "no_record")
        self.assertEqual(result["early"], {"prebranch": 0, "primary-entry": 0})

    def test_protocol_limits(self):
        parse = reader["parse"]
        self.assertEqual(parse(0, b"OH1,100,0,0,0,1,0\n", b"")["state"], "insufficient_bytes")
        self.assertEqual(parse(0, b"OH1,overflow\n", b"")["state"], "ambiguous")
        with self.assertRaisesRegex(ValueError, "counts exceed"):
            parse(0, b"OH1,2097136,0,0,0,200,60\n", b"")
        with self.assertRaisesRegex(ValueError, "counts exceed"):
            parse(0, b"OH1,50,0,0,0,1,1\n", b"")

    def test_inherits_exact_first_original_boot_and_byte_bound(self):
        shell = reader["shell"](NONCE, "0" * 64)
        self.assertEqual(shell.count("same_boot || exit 4"), 2)
        self.assertIn("/proc/last_kmsg", shell)
        self.assertIn("-N 2097137", shell)


if __name__ == "__main__":
    unittest.main()

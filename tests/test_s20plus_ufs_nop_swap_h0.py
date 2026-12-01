"""Register transitions, evidence decoding and recovery on the S20+ H0 swap path."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import verify_ufs_nop_swap_h0 as swap

CASES = {
    "good": ("nop-restored", 1, 9), "late": ("unproved-restored", 1, 9),
    "pending": ("hold", 1, 5), "never-completes": ("hold", 1, 5), "false-clear": ("hold", 1, 5), "foreign-bit": ("hold", 1, 5),
    "link-changed": ("hold", 1, 5), "ocs": ("hold", 1, 5), "wrong-type": ("hold", 1, 5),
    "busy": ("guard", 0, 0), "task-busy": ("guard", 0, 0), "wrong-original": ("guard", 0, 0),
    "alias": ("guard", 0, 0), "initial-error": ("guard", 0, 0),
    "stop-stuck": ("hold", 0, 1), "task-after-stop": ("hold", 0, 1), "base-stuck": ("hold", 0, 3),
    "restore-stuck": ("hold", 1, 7), "resume-stuck": ("hold", 1, 9),
}


def run_faults(path, compiler, emulator=()):
    (path / "linux").mkdir(exist_ok=True)
    for header in ("dma-mapping.h", "unaligned.h"):
        (path / "linux" / header).touch()
    binary = path / "swap-faults"
    subprocess.run([compiler, "-std=gnu11", "-O2", "-static", "-Wall", "-Wextra", "-Werror",
                    "-I", path, "-I", SRC/"ufs-link", Path(__file__).with_name("s20plus_ufs_nop_swap_faults.c"),
                    "-o", binary], check=True)
    for case, (state, issued, writes) in CASES.items():
        subprocess.run([*emulator, binary, case, state, str(issued), str(writes)], check=True)


class Swap(unittest.TestCase):
    def test_faults(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_faults(Path(tmp), "cc")

    def test_evidence(self):
        serial = "y2q-" + "a"*32
        nonce, request = swap.request(serial)
        prefix = request.replace(b"Y2Q7 L", b"Y2Q7 R")[:-1] + b" "
        for payload in swap.VALID:
            self.assertEqual(swap.response(prefix+payload+b"\n", serial, nonce)["issued"], int(payload[-1:]))
        good = prefix+b"nop-restored 1\n"
        for bad in (good[:-1], good+good, good.replace(nonce, b"x"*32), good.replace(b"a"*32, b"b"*32),
                    prefix+b"nop-restored 0\n", prefix+b"hold 2\n", prefix+b"unproved-restored 0\n"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                swap.response(bad, serial, nonce)

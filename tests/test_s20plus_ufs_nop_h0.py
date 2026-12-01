"""Check NOP evidence binding and the same producer on DMA failures."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import ufs_nop_wire as wire


class Nop(unittest.TestCase):
    def test_frames(self):
        serial = "y2q-" + "a" * 32
        challenge = b"b" * 32
        prefix = b"\nY2Q7 R " + b"a" * 32 + b" " + challenge + b" "
        for state in wire.SENT | wire.UNSENT:
            count = int(state in wire.SENT)
            frame = prefix + state + b" " + str(count).encode() + b"\n"
            self.assertEqual(wire.response(frame, serial, challenge), dict(state=state.decode(), issued=count))
            for bad in (frame[:-1], frame + frame, frame.replace(challenge, b"c"*32),
                        frame.replace(b"a"*32, b"d"*32), frame[:-2] + str(1-count).encode() + b"\n"):
                with self.subTest(state=state, bad=bad), self.assertRaises(ValueError):
                    wire.response(bad, serial, challenge)

    def test_producer_faults(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"linux").mkdir()
            for header in ("dma-mapping.h", "unaligned.h"):
                (root/"linux"/header).touch()
            binary = root/"faults"
            subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", root,
                            "-I", SRC/"ufs-link", Path(__file__).with_name("s20plus_ufs_nop_faults.c"),
                            "-o", binary], check=True)
            for fault in ("good", "outstanding", "late", "run-changed", "ocs", "type",
                          "tag", "untouched", "response", "has-data"):
                state = "bad-response"
                if fault == "good":
                    state = "nop-in"
                elif fault in ("late", "outstanding", "run-changed"):
                    state = "uncertain"
                with self.subTest(fault=fault):
                    subprocess.run([binary, fault, state], check=True, capture_output=True)

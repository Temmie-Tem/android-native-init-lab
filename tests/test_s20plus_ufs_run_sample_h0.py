"""The sampler accepts exactly one matching frame and makes only bit-level claims."""
from pathlib import Path
import sys
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import ufs_run_sample_wire as wire


class SampleWire(unittest.TestCase):
    def setUp(self):
        self.serial = "y2q-" + "1" * 32
        self.nonce, _ = wire.request(self.serial)
        self.prefix = b"\nY2Q7 R " + self.serial[4:].encode() + b" " + self.nonce + b" "

    def decode(self, payload):
        return wire.response(self.prefix + payload, self.serial, self.nonce)

    def test_independent_status_bits(self):
        body = b"sample 0 00000001 80000001 0000013f 800005e4\n"
        report = self.decode(body)
        self.assertEqual((report["utmrlrsr"], report["interrupt"]), (0x80000001, 0x800005e4))
        self.assertTrue(all(wire.indications(report).values()))
        empty = self.decode(b"sample 0 00000001 00000000 00000000 00000000\n")
        self.assertFalse(any(wire.indications(empty).values()))
        for name in wire.STOPS:
            self.assertIsNone(wire.indications(self.decode(name + b" 0\n")))
        self.assertIsNone(wire.indications(self.decode(b"gate 0 UTRLRSR 00000000\n")))

    def test_reject_contradictory_truncated_or_unbound_frame(self):
        good = self.prefix + b"sample 0 00000001 00000000 0000010f 00000400\n"
        for frame in (good[:-1], good + good, good.replace(self.nonce, b"0"*32),
                      good.replace(self.serial[4:].encode(), b"2"*32),
                      good.replace(b"sample 0", b"sample 1"), good.replace(b"00000001", b"00000003"),
                      good.replace(b"0000010f", b"0010f"), good.replace(b"00000400", b"100000400"),
                      self.prefix + b"gate 0 UTRLRSR 00000001\n", self.prefix + b"gate 0 IE 00000000\n",
                      self.prefix + b"gate 0 UTMRLRSR 00000001\n", self.prefix + b"linked 0\n"):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                wire.response(frame, self.serial, self.nonce)

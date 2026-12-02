import importlib.util
from pathlib import Path
import unittest

DIR = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0/usb-route-receipt"
spec = importlib.util.spec_from_file_location("route_diagnostic_reader", DIR/"reader.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


class RouteReceipt(unittest.TestCase):
    def test_authenticated_sample_values(self):
        for code in range(256):
            r = reader.observation(bytes((8, 11 if code == 9 else 12, 1, 63, 5, 0x11, 1, code)))
            self.assertEqual((r["before"], r["opcode_reply"], r["after"]), (63, 17, code))
            if code not in (9, 63):
                self.assertEqual(reader.observation(bytes((8, 9, 1, code, 0, 0, 0, 0)))["before"], code)

    def test_failed_or_incomplete_stage(self):
        for tx in range(5):
            r = reader.observation(bytes((8, 10, 1, 63, tx, 0, 0, 0)))
            self.assertIsNone(r["after"])
            self.assertIsNone(r["opcode_reply"])
        incomplete = reader.observation(bytes((7, 0, 1, 63, 5, 9, 0, 0)))
        self.assertIsNone(incomplete["after"])

    def test_impossible_or_partial(self):
        for fields in ((8, 11, 1, 63, 5, 9, 0, 0), (8, 8, 1, 63, 0, 0, 0, 0),
                       (7, 0, 1, 63, 3, 9, 0, 0), (2, 0, 1, 9, 0, 0, 0, 0)):
            with self.assertRaises(ValueError):
                reader.observation(bytes(fields))
        self.assertEqual(reader.parse(0, b"UR1,10,0\n", b"")["state"], "insufficient_bytes")
        self.assertEqual(reader.parse(0, b"UR1,2097136,0\n", b"")["state"], "no_record")
        self.assertEqual(reader.parse(0, b"UR1,overflow\n", b"")["state"], "ambiguous")

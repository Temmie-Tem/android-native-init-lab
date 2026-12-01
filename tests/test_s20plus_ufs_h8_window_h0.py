"""Exercise change attribution and reject windows that the candidate cannot emit."""
from pathlib import Path
import sys
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import ufs_h8_window_wire as wire


class PassiveWindow(unittest.TestCase):
    serial = "y2q-" + "a" * 32
    nonce = b"b" * 32

    def frame(self, payload):
        return b"\nY2Q7 R " + self.serial[4:].encode() + b" " + self.nonce + b" " + payload + b"\n"

    def test_all_h8_bit_pairs(self):
        for old in (0, 0x20, 0x40, 0x60):
            for new in (0, 0x20, 0x40, 0x60):
                payload = f"p 0 00000001 0000010f {0x400|old:08x} 00000064 00000001 0000010f {0x400|new:08x} 00000064"
                r = wire.response(self.frame(payload.encode()), self.serial, self.nonce)
                with self.subTest(old=old, new=new):
                    self.assertEqual(r["is_bits_cleared"], old & ~new)
                    ok = old & ~new == 0
                    self.assertEqual(r["comparable"], ok)
                    self.assertEqual(r["new_hibern8_enter"], bool((new & ~old) & 0x40) if ok else None)
                    self.assertEqual(r["new_hibern8_exit"], bool((new & ~old) & 0x20) if ok else None)

    def test_invalid_or_unbound_frame(self):
        good = self.frame(b"p 0 00000001 0000010f 00000400 00000000 00000001 0000010f 00000440 00000000")
        self.assertEqual(len(good.split(b" ", 4)[4]), 76)
        for bad in (good[:-1], good + good, good.replace(b"p 0 ",b"p 1 "), good.replace(self.nonce,b"c"*32),
                    good.replace(self.serial[4:].encode(), b"e"*32), good.replace(b"p 0 00000001",b"p 0 00000000"),
                    good.replace(b"00000440",b"0000440"), good.replace(b"00000440",b"100000440"),
                    self.frame(b"sample 0 00000001 00000000 0000010f 00000400")):
            with self.subTest(frame=bad), self.assertRaises(ValueError):
                wire.response(bad,self.serial,self.nonce)

    def test_stops_have_no_sample(self):
        stop = wire.response(self.frame(b"gate 0 UTMRLDBR 12345678"), self.serial, self.nonce)
        self.assertEqual(stop, dict(state="gate",sent=0,register="UTMRLDBR",value=0x12345678))

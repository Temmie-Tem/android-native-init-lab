"""Reject incomplete, misbound and producer-impossible local attribute reports."""
from pathlib import Path
import sys
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src/mainline/s20plus_y2q_h0"
sys.path.insert(0, str(SRC))
import ufs_local_get_wire as wire


class LocalGet(unittest.TestCase):
    serial = "y2q-" + "a"*32
    nonce = b"b"*32
    prefix = b"\nY2Q7 R " + b"a"*32 + b" " + nonce + b" "

    def test_complete_only(self):
        body = b"m7 00000400 " + b" ".join(f"{n:08x}".encode() for n in (1,0x11,4,3,1,2,4)) + b"\n"
        frame = self.prefix + body
        v = wire.response(frame, self.serial, self.nonce)
        self.assertEqual(len(body), 75)
        self.assertEqual(tuple(v[k] for k in wire.FIELDS), (1,0x11,4,3,1,2,4))
        self.assertEqual((v["initial_is"],v["issued"]), (0x400,7))
        for bad in (frame[:-1], frame+frame, frame.replace(self.nonce,b"c"*32),
                    frame.replace(b"a"*32,b"d"*32), frame.replace(b"00000400", b"00000420"),
                    self.prefix+body.rsplit(b" ",1)[0]+b"\n", frame.replace(b"00000004",b"100000004")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                wire.response(bad, self.serial, self.nonce)

    def test_stops_never_supply_attributes(self):
        for reason,issued,initial,last,code in (("guard",0,0x404,0x404,0),("guard",7,0,0x400,0),
                                                ("completion",1,0x400,0x420,0),("result",7,0,0x400,1)):
            body = f"stop {reason} {issued} {initial:08x} {last:08x} {code:02x}\n".encode()
            r = wire.response(self.prefix+body, self.serial, self.nonce)
            self.assertEqual(r["reason"],reason)
            self.assertFalse(set(wire.FIELDS).intersection(r))
        for body in (b"result 0", b"stop result 0 00000400 00000400 01",
                     b"stop result 7 00000400 00000400 00", b"stop baseline 7 00000400 00000400 00",
                     b"stop completion 1 00000400 00000400 00", b"stop guard 7 00000400 00000000 00",
                     b"stop guard 0 00000000 00000400 00", b"stop result 1 00000404 00000400 01"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                wire.response(self.prefix+body+b"\n", self.serial, self.nonce)

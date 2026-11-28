"""One-slot direction evidence for the qualified y2q register traversal."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "workspace/public/src/mainline/s20plus_y2q_h0"))
import tlmm_direction_h0 as reader

KEY = bytes(range(16))
ANCHOR = reader.frames(KEY.hex())["fixed_anchor"]
INSTANCE = reader.digest(ANCHOR[24:40], KEY)


def slot(seq, pin, returned, tile, offset):
    payload = b"TLD3" + struct.pack("<5I", seq, pin+1, returned+1, tile, offset)
    return payload + reader.digest(payload, INSTANCE)


def read(left, right, anchor=ANCHOR):
    return reader.decode(anchor + bytes(80) + left + right, KEY.hex())["directions"]


class DirectionSlots(unittest.TestCase):
    def test_torn_and_mixed(self):
        a = slot(81, 44, 39, 1, 0x2c000)
        b = slot(354, 180, 180, 1, 0xb8000)
        # Fixed anchors can recur. Both independent receipts survive.
        self.assertEqual([(r["before_gpio"], r["returned_gpio"]) for r in read(a, b)],
                         [(44, 39), (180, 180)])
        torn = bytearray(b)
        torn[-1] ^= 1
        self.assertEqual(len(read(a, torn)), 1)
        epoch = b"TLEPOCH2" + KEY + b"x"*16 + bytes(24)
        self.assertEqual(read(a, b, epoch + reader.digest(epoch, KEY)), [])
        with self.assertRaises(ValueError):
            read(a, b, reader.frames("ff"*16)["fixed_anchor"])

    def test_impossible_authenticated_fields(self):
        for fields in ((1, 40, -1, 1, 0x28000), (1, 0, -1, 0, 0), (81, 44, 43, 1, 0x2c000),
                       (81, 44, 39, 1, 0x2c004), (353, 180, 179, 1, 0xb4000),
                       (355, 180, 179, 1, 0xb8000), (2, 0, 0, 1, 0)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                read(slot(*fields), bytes(40))
        self.assertIsNone(read(slot(1, 0, -1, 1, 0), bytes(40))[0]["returned_gpio"])


if __name__ == "__main__":
    unittest.main()

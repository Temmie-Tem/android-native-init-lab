"""Fresh challenge, full frame and independent first-flush outcomes."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"workspace/public/src/mainline/s20plus_y2q_h0"))
import acm_nonce_h0 as wire


class NonceProtocol(unittest.TestCase):
    def test_freshness_and_direction(self):
        serial = "y2q-" + "3f"*16
        challenge, query = wire.request(serial)
        other, _ = wire.request(serial)
        self.assertNotEqual(challenge, other)
        self.assertEqual(query, b"\nY2Q6 Q "+serial[4:].encode()+b" "+challenge+b"\n")
        reply = query.replace(b" Q ", b" R ")[:-1] + b" 7bb\n"
        state, facts = wire.response(reply, serial, challenge)
        self.assertEqual(state, 0x7bb)
        self.assertTrue(all(facts[k] for k in ("gpio24_return","wait_completed","outer_return")))
        self.assertIs(wire.response(reply.replace(b"7bb",b"047"), serial, challenge)[1]["outer_return"], False)
        for frame in (query, reply[:-1], reply+reply, reply.replace(b"7bb",b"fff"),
                      reply.replace(b"7bb", b"73b"), reply.replace(challenge, other)):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                wire.response(frame, serial, challenge)
        with self.assertRaises(ValueError):
            wire.response(reply, "y2q-"+"44"*16, challenge)

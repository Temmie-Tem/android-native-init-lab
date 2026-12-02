"""The host may read cached NOP telemetry without turning it into a new operation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'workspace/public/src/mainline/s20plus_y2q_h0'))
import ufs_owned_readback_wire as wire

SERIAL = 'y2q-' + 'a'*32
OP, POLL = b'b'*32, b'c'*32
PREFIX = b' '.join((b'\nY2Q7 S', SERIAL[4:].encode(), OP, POLL)) + b' '


class CachedReadback(unittest.TestCase):
    def test_operation_is_never_reused_as_query_nonce(self):
        with patch.object(wire.secrets, 'token_hex', side_effect=[OP.decode(), POLL.decode()]):
            challenge, query = wire.query_request(SERIAL, OP)
        self.assertEqual(challenge, POLL)
        self.assertEqual(query, b' '.join((b'Y2Q7 Q', SERIAL[4:].encode(), OP, POLL))+b'\n')
        with self.assertRaises(ValueError):
            wire.query_request(SERIAL, OP[:-1])

    def test_reachable_outcomes_and_wrong_issued_counts(self):
        before = b'no-controller register-failed unbound resource power clocks version guard hold'.split()
        after = b'nop-stopped timeout-hce-off hold'.split()
        for state in set(before + after + [b'idle', b'linked']):
            for count, allowed in ((b'0', before), (b'1', after)):
                body = state + b' ' + count
                with self.subTest(body=body):
                    frame = PREFIX + body + b'\n'
                    if state in allowed:
                        self.assertEqual(wire.query_response(frame, SERIAL, OP, POLL), body)
                    else:
                        with self.assertRaises(ValueError):
                            wire.query_response(frame, SERIAL, OP, POLL)

    def test_require_one_complete_correlated_status_frame(self):
        good = PREFIX + b'hold 1\n'
        for frame in (good[:-1], good + good, good.replace(b'Y2Q7 S', b'Y2Q7 R'),
                      good.replace(OP, POLL), good.replace(POLL, OP), good.replace(b'a'*32, b'd'*32)):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                wire.query_response(frame, SERIAL, OP, POLL)
        with self.assertRaises(ValueError):
            wire.query_response(good.replace(POLL, OP), SERIAL, OP, OP)

"""The terminal form is authenticated and cannot be mistaken for package success."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workspace/public/src'))
from mainline.s22plus_root_handoff_h0 import apt_wire as wire

class StageEightResultTest(unittest.TestCase):
    token = bytes(range(32))
    key = bytes(reversed(range(32)))
    stamp = 80000

    def body(self, ordinal=8, stamp=stamp):
        return wire.PROGRESS_BODY.pack(ordinal, stamp, self.token)

    def decode(self, msg, **options):
        return wire.install_progress(msg, 8, self.token, 75000, 555000, **options)

    def test_original_success_shape_is_unchanged(self):
        self.assertEqual(self.decode(self.body()), self.stamp)
        self.assertEqual(self.decode(self.body(), stage8_terminal=True), self.stamp)

    def test_authenticated_failures_have_the_actual_disposition(self):
        cases = [
            ((0, 1, 0), ('ack-7', 'timeout', None, None)),
            ((3, 2, 100), ('index-download', 'exit', 100, None)),
            ((3, 2, 137), ('index-download', 'exit', 137, None)),
            ((3, 3, 9), ('index-download', 'signal', None, 9)),
        ]
        for detail, expected in cases:
            with self.subTest(detail=detail):
                body = self.body() + bytes(detail)
                args = (self.key, wire.PROGRESS, bytes([1])*16, bytes([2])*32, self.token, body)
                raw = wire.packet(*args, stage8_terminal=True)
                with self.assertRaises(ValueError):
                    wire.request(self.key, raw)
                with self.assertRaises(ValueError):
                    wire.request(self.key, raw[:-1] + bytes([raw[-1] ^ 1]), stage8_terminal=True)
                checked = wire.request(self.key, raw, stage8_terminal=True)[-1]
                with self.assertRaises(wire.Stage8Failure) as stopped:
                    self.decode(checked, stage8_terminal=True)
                report = stopped.exception.report
                self.assertEqual(tuple(report[k] for k in ('operation','outcome','exit_code','signal')), expected)

    def test_unknown_or_misbound_data_never_certifies_failure_or_success(self):
        rows = [self.body() + bytes(t) for t in
                [(1,1,0), (0,1,1), (3,2,0), (3,3,65), (0,2,1), (10,2,1), (3,4,1)]]
        rows.extend([self.body(7) + bytes([0,1,0]), self.body(stamp=555000) + bytes([3,2,1]),
                     wire.PROGRESS_BODY.pack(8,self.stamp,bytes(32)) + bytes([3,2,1])])
        for body in rows:
            with self.subTest(body=body):
                with self.assertRaises(ValueError) as stopped:
                    self.decode(body, stage8_terminal=True)
                self.assertNotIsInstance(stopped.exception, wire.Stage8Failure)
        with self.assertRaises(ValueError) as stopped:
            self.decode(self.body() + bytes([3,2,1]))
        self.assertNotIsInstance(stopped.exception, wire.Stage8Failure)

if __name__ == '__main__':
    unittest.main()

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workspace/public/src'))
from mainline.s22plus_root_handoff_h0 import apt_wire as wire


class TreeVerdictTest(unittest.TestCase):
    key = bytes(range(32))
    boot = bytes(range(16))
    task = bytes(range(32, 64))
    token = bytes(range(64, 96))
    paths = ('etc/one', 'var/two')

    def outcome(self, op, kind, code, index):
        body = wire.PROGRESS_BODY.pack(4, 70000, self.token) + wire.TREE_DETAIL.pack(op, kind, code, index)
        packet = wire.packet(self.key, wire.PROGRESS, self.boot, self.token, self.task, body, tree_terminal=True)
        with self.assertRaises(ValueError):
            wire.request(self.key, packet)
        with self.assertRaises(ValueError):
            wire.request(self.key, packet[:-1]+bytes([packet[-1]^1]), tree_terminal=True)
        got = wire.request(self.key, packet, tree_terminal=True)[-1]
        for ordinal, token, earliest in ((3, self.token, 60000), (4, self.task, 60000), (4, self.token, 70001)):
            with self.assertRaises(ValueError) as stopped:
                wire.install_progress(got, ordinal, token, earliest, 555000, tree_paths=self.paths)
            self.assertNotIsInstance(stopped.exception, wire.TreeFailure)
        return wire.install_progress(got, 4, self.token, 60000, 555000, tree_paths=self.paths)

    def test_terminal_does_not_return_stage_success(self):
        for detail, outcome in [((1,1,0,0),'timeout'), ((2,2,23,0),'exit'), ((3,3,9,0),'signal'),
                                ((3,4,24,2),'fields'), ((3,4,128,1),'missing'), ((3,4,129,0),'unexpected'),
                                ((3,4,130,1),'duplicate'), ((4,4,0,0),'mismatch')]:
            with self.subTest(detail=detail), self.assertRaises(wire.TreeFailure) as stopped:
                self.outcome(*detail)
            report=stopped.exception.report
            self.assertEqual(report['outcome'],outcome)
            if outcome=='fields':
                self.assertEqual((report['reference_path'],report['fields']),('var/two',['size','content']))

    def test_impossible_terminal_is_not_scientific_evidence(self):
        for detail in [(1,1,1,0),(2,2,0,0),(3,2,65,0),(3,3,65,0),
                       (3,4,129,1),(3,4,16,0),(3,4,1,3),(3,4,0,1),(4,4,0,1)]:
            with self.subTest(detail=detail),self.assertRaises(ValueError) as stopped:
                self.outcome(*detail)
            self.assertNotIsInstance(stopped.exception,wire.TreeFailure)

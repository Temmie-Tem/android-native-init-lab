"""Retirement is advisory. A changed tip or an incoming reference must stop it."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workspace/public/src/scripts/lab'))
import check_retirement as check


class Retirement(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / 'workspace/private/scratch'
        scratch.mkdir(parents=True, exist_ok=True)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(dir=scratch)))
        self.target = folder / 'donor'
        self.other = folder / 'consumer'
        self.audit = folder / 'private/outputs/audit'
        for path in (self.target, self.other, self.audit):
            path.mkdir(parents=True)
        (self.audit / 'unreadable.json').write_text('[]')

    def scan(self):
        check.inbound([str(self.target), str(self.other)], {self.target}, self.audit)

    def test_no_edges_then_broken_link(self):
        (self.target / 'alias').symlink_to('local')
        self.scan()
        (self.other / 'input').symlink_to('../donor/missing')
        with self.assertRaisesRegex(SystemExit, 'incoming references'):
            self.scan()

    def test_reference_crossing_read_boundary(self):
        (self.other / 'pair.json').write_bytes(b' ' * (1048576 - 2) + b'donor/private')
        with self.assertRaisesRegex(SystemExit, 'incoming references'):
            self.scan()

    def test_ignored_private_data_or_new_tip_stops_check(self):
        row = {'tip at start': 'a', 'branch': 'topic'}
        with patch.object(check, 'git', return_value=b'b'):
            with self.assertRaisesRegex(SystemExit, 'changed HEAD'):
                check.status(row, self.target)
        with patch.object(check, 'git', side_effect=[b'a', b'topic', b'', b'!! private/input\0']):
            with self.assertRaisesRegex(SystemExit, 'ignored file'):
                check.status(row, self.target)


if __name__ == '__main__':
    unittest.main()

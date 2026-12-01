"""V22 changed-row and directory-location evidence with a bounded archive fixture."""
import hashlib
import stat
import unittest
from unittest.mock import patch

from test_s22plus_mainline_root_census import bounds, w, report_modes


class CensusPaths(unittest.TestCase):
    def setUp(self):
        self.table = [(b'boot', stat.S_IFDIR, 0, True), (b'etc', stat.S_IFDIR, 0, True),
                      (b'etc/conf', stat.S_IFREG, 42, True), (b'var/lib', stat.S_IFDIR, 0, False)]
        self.header = dict(errno=0, inspected=4, changed=1, missing=0, unlisted_names=2,
                           critical_mismatches=1, hashed_bytes=0, directories=5)
        self.root = self.token(5, b'extra')
        self.implicit = self.token(4, b'var/lib/lab')
        self.lookup = patch.object(bounds, 'rows', return_value=self.table)
        self.lookup.start()
        self.addCleanup(self.lookup.stop)

    @staticmethod
    def token(parent, name):
        digest = hashlib.sha256(name).digest()
        return [parent, int.from_bytes(digest[:4], 'big'), int.from_bytes(digest[4:8], 'big')]

    def decode(self, *, bad=(3,), entries=None, counts=None):
        entries = self.root + self.implicit if entries is None else entries
        fields = [*bad, *([0] * (8 - len(bad))), *entries, *([0] * (240 - len(entries)))]
        return w.census_path_report(fields, self.header | (counts or {}))

    def test_observed_rows_and_name_prefix(self):
        facts = self.decode()
        self.assertTrue(facts['complete'])
        self.assertEqual(facts['differing'], [{'row': 3, 'missing': False}])
        self.assertEqual(facts['unlisted'][1]['path_sha256_prefix'], '9f9d3023b1250e50')

    def test_rejects_reordered_parents_and_impossible_counts(self):
        for kw in (dict(entries=self.implicit + self.root),
                   dict(entries=self.root + self.token(4, b'var/lib/other')),
                   dict(entries=self.root + self.token(3, b'etc/conf/bogus')),
                   dict(bad=(1,), entries=self.token(1, b'boot/new') + self.implicit,
                        counts={'directories': 4, 'hashed_bytes': 42}),
                   dict(counts={'hashed_bytes': 10})):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.decode(**kw)

    def test_errored_partial_report_preserves_locations(self):
        facts = self.decode(bad=(), entries=self.root, counts=dict(errno=110, inspected=0,
                            changed=0, missing=0, critical_mismatches=0, unlisted_names=1, directories=0))
        self.assertFalse(facts['complete'])

    def test_wire_width_and_write_exclusion(self):
        self.assertEqual(report_modes.FIELDS[22], 106 + 8 + 3 * 80)
        self.assertLess(11 * report_modes.FIELDS[22], report_modes.ENVELOPE[22])
        flags = report_modes.defines(22, observer=True)
        self.assertIn('G0Q_CENSUS_PATHS', flags)
        self.assertNotIn('G0Q_NATIVE_WRITE', flags)

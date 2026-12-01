"""V21 census and authenticated result semantics. All frames are host fixtures."""
import errno
import stat
import subprocess
import unittest

from test_s22plus_ufs_native_mount_v1 import ROOT, LINK, ID, KEY, WIT, good, record, report_modes, w, words


import root_census_bounds as bounds


requires_reference = unittest.skipUnless((ROOT / bounds.REFERENCE).is_file(), "private comparison table absent")


def census_frame(suffix):
    fields = good()
    fields[2] = report_modes.tag(21)
    fields[73:81] = words(w.CENSUS_SUPER_SHA256)
    return fields + suffix


def decode(fields):
    return w.result(record(fields), WIT, KEY, ID, report_version=21)


# The final kernel QEMU runs on a read-only Debian fixture and a modified clone.
REFERENCE = [0, 9007, 9004, 0, 3, 0, 63, 9070, 199364898, 1006]
CHANGED_INIT = [0, 9007, 9003, 0, 4, 1, 63, 9070, 199295394, 1006]


class RootCensus(unittest.TestCase):
    @requires_reference
    def test_completed_measurements_keep_their_differences(self):
        for suffix in (REFERENCE, CHANGED_INIT):
            with self.subTest(suffix=suffix):
                facts = decode(census_frame(suffix))
                self.assertEqual(facts['status'], 'UFS_LINK_COMPLETED')
                self.assertEqual(facts['report'], 'V21_ROOT_CENSUS')
                self.assertEqual(facts['census']['critical_mismatches'], suffix[5])
                self.assertFalse(facts['census']['root_execution_admitted'])
                self.assertFalse(facts['gate']['writes_possible'])
                self.assertNotIn('write', facts)

    @requires_reference
    def test_partial_vm_scan_does_not_cancel_recovery_or_admit_root(self):
        # A single fixture module invocation with a 10-ms deadline.
        partial = [-errno.ETIMEDOUT, 32, 32, 0, 0, 0, 4, 163, 4689, 8]
        facts = decode(census_frame(partial))
        self.assertEqual(facts['status'], 'NO_PROOF')
        self.assertEqual(facts['census']['errno'], errno.ETIMEDOUT)
        self.assertTrue(w.return_allowed(facts))
        self.assertFalse(facts['census']['root_execution_admitted'])

    @requires_reference
    def test_archived_geometry_constrains_completed_and_partial_reports(self):
        impossible = (
            [0, 9007, 9007, 0, 0, 0, 0, 0, 0, 2],
            [0, 9007, 9004, 0, 3, 0, 63, 9070, 0, 2],
            [-errno.EIO, 0, 0, 0, 0, 0, 0, 0, 199607948, 1006],
            [-errno.EIO, 32, 32, 0, 0, 0, 4, 163, 4689, 1],
            [0, 9007, 9007, 0, 0, 0, 63, 9070, 199607947, 1006],
            [0, 9007, 9007, 0, 0, 0, 63, 9069, 199607948, 1006],
        )
        for suffix in impossible:
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                decode(census_frame(suffix))

    def test_partial_hash_can_include_only_the_next_regular_file(self):
        # A lookup of b can be in progress while only a has been counted.
        table = [(b"a", stat.S_IFREG, 10, True), (b"b", stat.S_IFREG, 20, True)]
        partial = [-errno.EIO, 1, 1, 0, 0, 0, 0, 2, 12, 1]
        self.assertTrue(bounds.feasible(table, partial))
        partial[8] = 31
        self.assertFalse(bounds.feasible(table, partial))
        partial[8] = 9
        self.assertFalse(bounds.feasible(table, partial))

    def test_frozen_mount_before_the_census(self):
        fields = census_frame([-errno.EINPROGRESS] + [0] * 9)
        fields[:2] = [-errno.ETIMEDOUT, 10]
        fields[83:96] = [-errno.EINPROGRESS, 0, 0, *([0] * 8), -errno.EINPROGRESS, -errno.EINPROGRESS]
        facts = decode(fields)
        self.assertTrue(facts['timed_out'])
        self.assertEqual(facts['status'], 'NO_PROOF')
        self.assertTrue(w.return_allowed(facts))

    @requires_reference
    def test_rejects_inconsistent_or_foreign_fields(self):
        for index, value in ((0, 1), (1, 9006), (5, 10), (6, 9071), (7, 20001),
                             (8, 199607949), (9, 0)):
            suffix = REFERENCE.copy()
            suffix[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode(census_frame(suffix))
        for index, value in ((2, report_modes.tag(20)), (73, 0), (96, -errno.EINPROGRESS)):
            fields = census_frame(REFERENCE)
            fields[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                decode(fields)

    def test_mode_never_selects_the_v20_write_window(self):
        self.assertTrue(report_modes.modes(21)['native_mount'])
        self.assertFalse(report_modes.modes(21)['native_write'])
        self.assertIn('G0Q_NATIVE_CENSUS', report_modes.defines(21, observer=True))
        self.assertNotIn('G0Q_NATIVE_WRITE', report_modes.defines(21, observer=True))
        self.assertEqual(report_modes.version_of(**report_modes.modes(21)), 21)


    def test_compiled_guest_report_dimensions_and_conflicting_modes(self):
        args = ["cc", "-E", "-dM", "-x", "c", *["-D" + define for define in report_modes.defines(21, observer=True)],
                str(LINK / "link-report.h")]
        output = subprocess.check_output(args, text=True)
        self.assertIn("#define G0Q_REPORT_FIELDS 106\n", output)
        self.assertIn("#define G0Q_REPORT_TAG 0xf0600000U\n", output)
        self.assertIn("#define G0Q_REPORT_BYTES 2048U\n", output)
        conflict = subprocess.run(args[:1] + ["-DG0Q_NATIVE_WRITE"] + args[1:], capture_output=True)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn(b"requires the read-only mount", conflict.stderr)

    def test_unauthenticated_census_result_rejected(self):
        raw = bytearray(record(census_frame(REFERENCE)))
        raw[-1] ^= 1
        with self.assertRaises(ValueError):
            w.result(bytes(raw), WIT, KEY, ID, report_version=21)

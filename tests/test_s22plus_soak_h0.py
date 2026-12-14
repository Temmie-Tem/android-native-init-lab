"""Local model and negative checks, never a live candidate or a new admission path."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path[:0] = [str(SRC), str(SRC / "scripts/revalidation"), str(SRC / "scripts/host_tools")]
from mainline.s22plus_soak_h0 import rehearse as model
from mainline.s22plus_root_handoff_h0 import m4_collect
from mainline.s22plus_wdt_h0.session import sustain
from s22plus_native_records_v3 import SessionError


class DesignTests(unittest.TestCase):
    def test_live_checker_rejects_540_minutes_even_with_time_left(self):
        with self.assertRaisesRegex(SessionError, "invalid guest budget"):
            m4_collect.check_budget(model.PROPOSED_LIMIT * 10**9, "departure", 0,
                                    service_minutes=540)

    def test_old_reducer_rejects_hypothetical_case(self):
        with self.assertRaisesRegex(ValueError, "long case"):
            sustain.measurement(b"", "lan32410", 1)

    def test_recovery_budget_includes_late_reset_and_android(self):
        self.assertEqual(model.NORMAL_COST, 33770)
        self.assertEqual(model.FAULT_COST, 34747)
        self.assertEqual(model.RESERVE * 10**9, m4_collect.ANDROID_RESERVE)
        self.assertEqual(model.margin_seconds(35100, 0, 35100), 353)
        for total in [2100, 32400, model.NORMAL_COST]:
            self.assertLess(model.margin_seconds(total, 0, 50000), 0)

    def test_strict_departure_and_expiry(self):
        self.assertEqual(model.margin_seconds(35100, 352, 40000), 1)
        self.assertEqual(model.margin_seconds(35100, 353, 40000), 0)
        self.assertEqual(model.margin_seconds(35100, 0, 34746), -1)
        self.assertEqual(model.margin_seconds(35100, 0, 34747), 0)
        for value in (False, -1, 0.1):
            with self.assertRaises(ValueError):
                model.margin_seconds(35100, value, 40000)

    def test_short_fallback_on_reentry_is_essential(self):
        # A second full-duration window cannot fit under the proposed budget.
        self.assertGreater(model.FAULT_COST - 825 + model.LAST_RESET, model.PROPOSED_LIMIT)

    def test_legacy_capacity_crossings(self):
        self.assertEqual(model.expected(32442),
                         (41, 32506000, 32442000, 6489, 162081, 541,
                          3242, 32410, 129600, 8493465600))
        self.assertEqual(model.expected(1275)[3], 256)
        self.assertEqual(model.expected(1280)[3], 257)
        self.assertEqual(model.expected(13117)[4], 65536)
        self.assertEqual(model.expected(16405)[8], 65537)
        self.assertGreater(model.expected(16405)[9], 2**32-1)

    def test_late_seal_can_be_too_late_for_the_guardian(self):
        # Even a B seal before the nominal storage cutoff can miss the guard.
        last_meter = 64 + 540*60
        self.assertLess(last_meter + 90, 32605)
        self.assertLess(64 + 32442 + 16, last_meter + 90)

    def test_fixed_step_offset_would_drift(self):
        # Synthetic 5013 ms progress vs a fixed one-minute battery schedule.
        self.assertGreater(540 * 12 * 5013 - 540 * 60000, 65000)

    def test_no_success_after_new_boot_or_incomplete_tail(self):
        for name, (inputs, result) in model.TAIL_CASES.items():
            with self.subTest(name=name):
                self.assertEqual(model.tail_model(**inputs), result)
                if name != "single_healthy_tail":
                    self.assertNotEqual(result, "NORMAL_TAIL_ONLY")

    def test_handoff_keeps_a_confirmed_timer(self):
        m = model.interruptions()
        self.assertEqual((m["orders"], m["rejected"]), (720, 719))
        self.assertEqual([p["confirmed_reset_bound_s"] for p in m["modeled_cuts"]],
                         [825]*5 + [32625]*2)
        self.assertEqual([p["consumed"] for p in m["modeled_cuts"]], [False] + [True]*6)

    def test_timer_gaps_and_unverified_arms(self):
        consume, confirm, arm, verify, retire, work = model.HANDOFF
        self.assertEqual(model.check_order((consume, confirm, retire, arm, verify, work)),
                         "no_timer")
        self.assertEqual(model.check_order((consume, confirm, arm, retire, verify, work)),
                         "unverified_timer")
        with self.assertRaises(ValueError):
            model.check_order((consume, confirm, arm, arm, retire, work))

    def test_partial_trace_is_never_a_completed_model(self):
        with self.assertRaises(ValueError):
            model.reconstruct(["N9 end"])


@unittest.skipUnless(shutil.which("cc"), "host compiler unavailable")
class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            binary = Path(d)/"fixture"
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            model.HERE / "trace.c", "-o", binary], timeout=25, check=True)
            cls.lines = subprocess.check_output([binary], timeout=10, text=True).splitlines()

    def test_native_fixture(self):
        points = model.reconstruct(self.lines)
        self.assertEqual(len(points), 542)
        self.assertEqual(points[-1]["modeled_bytes"], 8493465600)

    def test_reject_mutation_in_every_column(self):
        for pos in range(len(model.FIELDS)):
            with self.subTest(field=model.FIELDS[pos]):
                lines = self.lines.copy()
                fields = lines[539].split()
                fields[pos+2] = str(int(fields[pos+2]) + 1)
                lines[539] = " ".join(fields)
                with self.assertRaises(ValueError):
                    model.reconstruct(lines)

    def test_duplicate_deleted_reordered_or_concatenated(self):
        lines = self.lines
        bad = (lines[:10] + lines[11:], lines[:10] + lines[9:],
               lines[:10] + [lines[11], lines[10]] + lines[12:], lines + lines,
               lines[:-1], lines[:40] + lines[:40] + lines[80:])
        for changed in bad:
            with self.assertRaises(ValueError):
                model.reconstruct(changed)

    def test_fault_cannot_claim_success(self):
        with self.assertRaises(ValueError):
            model.reconstruct([r.replace("UNSEALED", "MODEL_COMPLETE") for r in self.lines])


if __name__ == "__main__":
    unittest.main()

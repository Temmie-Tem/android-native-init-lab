from __future__ import annotations

from pathlib import Path
import unittest

try:
    from tests._historical_goals import closed_resident_target
except ModuleNotFoundError:
    from _historical_goals import closed_resident_target


ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md"
PROCESS = ROOT / "docs/operations/DEVICE_ACTION_PROCESS_V2.md"
DESIGN = (
    ROOT
    / "docs/reports/"
    "S22PLUS_FYG8_P335_ATTENDED_RESIDENT_SESSION_DESIGN_H0_2026-09-04.md"
)
RESULT_REPORT = (
    ROOT
    / "docs/reports/"
    "S22PLUS_FYG8_P335_F1_ATTENDED_RESIDENT_PASS_2026-09-04.md"
)
GOAL = ROOT / "docs/archive/roadmaps/GOAL_THROUGH_P345_H0_REPAIR_2026-09-06.md"
LEDGER = ROOT / "docs/operations/CAMPAIGN_LEDGER_S22PLUS.md"


def compact(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class P335ResidentLeaseContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.live_target = compact(TARGET)
        cls.target = closed_resident_target()
        cls.process = compact(PROCESS)
        cls.design = compact(DESIGN)
        cls.result_report = compact(RESULT_REPORT)
        cls.goal = compact(GOAL)
        cls.ledger = LEDGER.read_text(encoding="utf-8")

    def test_lease_is_nonterminal_and_rollback_owned(self) -> None:
        self.assertIn("P329–P344 are consumed", self.live_target)
        self.assertIn("P335 is consumed and grants no P336 session or replay authority", self.live_target)
        self.assertIn("S22PLUS_RESIDENT_2026-12-18.md", self.live_target)
        self.assertIn("The lease is an intermediate nonterminal observation state", self.live_target)
        self.assertIn("Candidate replay and a replacement artifact remain forbidden", self.live_target)
        self.assertIn("only after exact rollback and final healthy rooted FYG8 Android return", self.live_target)
        for phrase in (
            "ordinary F1 journal at `OBSERVED`",
            "intermediate nonterminal observation state",
            "not `RESIDENT_HEALTHY`",
            "Candidate replay and a replacement artifact remain forbidden",
            "only after exact rollback and final healthy rooted FYG8 Android return",
        ):
            self.assertIn(phrase, self.target)
        for phrase in (
            "ordinary journal pauses at `OBSERVED`",
            "`RECOVERY_DOWNLOAD` remains the sole next ordinary state",
            "exact preapproved rollback remains the sole later partition effect",
        ):
            self.assertIn(phrase, self.process)

    def test_lease_is_finite_attended_and_same_boot(self) -> None:
        for phrase in (
            "at most one attended hour and 16 named read-only actions",
            "unchanged nonzero per-boot identity",
            "an uncertain intent or dispatch is never replayed",
            "unexpected reboot",
            "attendance loss",
        ):
            self.assertIn(phrase, self.target)

    def test_catalog_does_not_claim_general_shell(self) -> None:
        for phrase in (
            "host runner never accepts a caller command, shell fragment, path, executable or environment",
            "three named commands",
            "adds no persistent file, Android service, interactive PTY, file transfer, generic shell authority",
            "grants no D0, D1, F1, device, Odin, or live authority",
        ):
            self.assertIn(phrase, self.target + " " + self.design)

    def test_durable_publication_precedes_guard_release(self) -> None:
        self.assertIn(
            "no-clobber lease and guard are durably published and directory-fsynced",
            self.target,
        )
        self.assertIn(
            "No named action can start before the complete lease exists",
            self.design,
        )

    def test_lease_has_one_timer_and_one_session_per_action(self) -> None:
        for phrase in (
            "`OBSERVED -> candidate_boot_ready -> lease/guard`",
            "`s22plus_fyg8_p335_resident_lease_v1`",
            "owns its monotonic one-hour deadline",
            "separate append-only action intent/result journal",
            "at most one authenticated session for each of the 16 lease actions",
            "not independent D1 or standing authority",
        ):
            self.assertIn(phrase, self.target)

    def test_campaign_ledger_accounting_includes_p335(self) -> None:
        self.assertIn("s22plus-fyg8-p335", self.live_target)
        self.assertIn(
            "no campaign-ledger closure row is written while the lease remains active",
            self.design,
        )
        rows = [
            line
            for line in self.ledger.splitlines()
            if "| s22plus-fyg8-p335 |" in line
        ]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertIn("| 1 | F1 | CAMPAIGN_CLOSED | HEALTHY | PROVED | 1/1 |", row)
        self.assertIn("PASS_F1_V2_P335_AUTHENTICATED_ATTENDED_RESIDENT_AND_ROLLED_BACK", row)
        self.assertIn("P335 is consumed and never replayable", row)
        self.assertIn("P3.35 is closed, healthy, consumed and never replayable", self.goal)
        self.assertIn(
            "Formal verdict: `PASS_F1_V2_P335_AUTHENTICATED_ATTENDED_RESIDENT_AND_ROLLED_BACK`",
            self.result_report,
        )


if __name__ == "__main__":
    unittest.main()

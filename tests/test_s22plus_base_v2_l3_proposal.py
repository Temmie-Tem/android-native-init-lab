"""Offline checks for the unapplied FYG8 revision 169 proposal."""
from hashlib import sha256
from pathlib import Path
import re
import unittest

DOCS = Path(__file__).resolve().parents[1] / "docs"
DRAFT = DOCS / "operations/S22PLUS_L3_CHARGE_CAP_REV169_PROPOSAL.patch"
REPORT = DOCS / "reports/S22PLUS_L3_CHARGE_CAP_H0_2026-12-18.md"


class ChargeCapProposal(unittest.TestCase):
    def test_report_identifies_the_patch_and_both_projected_pins(self):
        section = REPORT.read_text().split("## Revision 169 proposal\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"](../operations/{DRAFT.name})", section)
        self.assertIn(sha256(DRAFT.read_bytes()).hexdigest(), section)
        patch = DRAFT.read_text()
        pins = re.findall(r"^\+(?:through L1 only, SHA-256 )?`([0-9a-f]{64})`\.$", patch, re.M)
        self.assertEqual(len(set(pins)), 2)
        for pin in pins:
            self.assertIn(pin, section)

    def test_revision_and_reviewed_l3_text(self):
        patch = DRAFT.read_text()
        self.assertIn("-Contract-Revision: **168** (supersedes revision 167;", patch)
        self.assertIn("+Contract-Revision: **169** (supersedes revision 168;", patch)
        self.assertIn("+**S22PLUS_BASE_V2_CAPABILITY · revision 169 ·", patch)
        # Exact added L3 text from r2 at 3d25e0c6e3, independent of the live contract.
        start = patch.index("+## L3 ·")
        lines = patch[start:patch.index("\n ", start)].splitlines()
        self.assertTrue(all(line.startswith("+") for line in lines))
        body = "".join(line[1:] + "\n" for line in lines)
        self.assertEqual(sha256(body.encode()).hexdigest(),
                         "45535aaf08c0d738ed3219ad5474bdea56c59e31e0f64df64240755162a745c0")

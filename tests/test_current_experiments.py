"""Check live routing separately from closed experiments and their snapshots."""
import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / "docs/operations"


class CurrentExperiments(unittest.TestCase):
    def test_goals_and_snapshots(self):
        for name, digest in (
            ("GOAL", "a37374e331a66b7f5dd067dd747d6283a24636b8e5029f1d548dda2a1b5b565f"),
            ("GOAL_S20PLUS", "6702723beec7073a49e6bd66f6a651dfafb076af08de9308d87958e3d7fac3ce"),
        ):
            archive = ROOT / f"docs/archive/goals/{name}_2026-12-24.md"
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), digest)
            goal = (ROOT / f"{name}.md").read_text()
            self.assertLess(len(goal.splitlines()), 150)
            self.assertIn(archive.name, goal)
            self.assertIn("docs/operations/CURRENT.md", goal)
            self.assertRegex(goal, r"(never|no) device authority")

    def test_historical_links_and_inactive_markers(self):
        goal = (ROOT / "GOAL.md").read_text()
        for anchor in ("autonomous-frontier", "service-persistence-trials",
                       "current-route-to-a-usable-server-december-6", "L520-L541"):
            self.assertIn(f'id="{anchor}"', goal)
        prior = (ROOT / "docs/archive/goals/GOAL_S20PLUS_2026-12-24.md").read_text()
        for page in (prior, (ROOT / "GOAL_S20PLUS.md").read_text()):
            for title, status in (
                ("P0 PID1 Odin F1", "P0_PID1_ODIN_F1_REVIEW_PENDING_NOT_ACTIVE"),
                ("P1 PID1 exec-handoff witness", "NO_PROOF_P1_PID1_WITNESS_RETURNED_RESIDENT_HEALTHY"),
            ):
                self.assertEqual(page.count(f"\n## Current {title} state\n\nStatus: `{status}`\n"), 1)

    def test_routes(self):
        for page in (ROOT / "README.md", ROOT / "README.ko.md", ROOT / "CONTRIBUTING.md",
                     OPS / "CURRENT.md", OPS / "EXPERIMENT_WORKFLOW.md"):
            text = page.read_text()
            if page.name != "CURRENT.md":
                self.assertIn("CURRENT.md", text)
            for target in ("S22PLUS", "S20PLUS"):
                self.assertIn(f"{target}_LEAN_CONTRACT.md", text)
            for link in re.findall(r"\]\(([^ )#]+)", text):
                if ":" not in link and not link.startswith("../../actions/") and link != "../../commits":
                    self.assertTrue((page.parent / link).exists(), (page, link))

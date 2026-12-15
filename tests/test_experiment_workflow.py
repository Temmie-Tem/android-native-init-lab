"""Offline examples for agent planning. No private fixtures or current grant required."""
import contextlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path[:0] = [str(SRC / "scripts/analysis"), str(SRC / "scripts/revalidation"), str(SRC)]
import experiment_workflow as workflow


def idle():
    return dict(schema="s22plus-autonomous-cycle-status-v1", open_effect=None, unclosed_dispatches=[],
                log_torn_lines=0, lease=dict(state="FREE", owner=None), grant=dict(valid=True),
                session_contract="ADOPTED", w3_qualification="QUALIFIED", adapter_wired=True,
                last_closed=dict(terminal_state="ANDROID_CLOSED_HEALTHY"), remaining_runs_today=2,
                precondition=dict(ok=True))


class Advisory(unittest.TestCase):
    def test_observe_original_owner_first(self):
        for data in (dict(open_effect={"run_id": "a"}), dict(unclosed_dispatches=["unknown"])):
            self.assertIn("original owner", workflow.session_issue(dict(idle(), **data, grant=dict(valid=False))))

    def test_unknown_never_counts_as_free(self):
        for data in (dict(log_torn_lines=1), dict(unclosed_dispatches=None),
                     dict(lease=dict(state="STALE", owner={})), dict(lease=dict(state="FREE", owner={})),
                     dict(lease=dict(state="HELD", owner={})), dict(grant=dict(valid=False)),
                     dict(session_contract="NOT_ADOPTED"), dict(w3_qualification="UNVERIFIED"),
                     dict(adapter_wired=False), dict(remaining_runs_today=0), dict(last_closed=None),
                     dict(precondition={"ok": False})):
            with self.subTest(data=data):
                self.assertTrue(workflow.session_issue(dict(idle(), **data)))
        self.assertIsNone(workflow.session_issue(idle()))

    def test_targets_do_not_inherit_session(self):
        for name in ("s20plus", "a90"):
            for args in ([], ["--campaign", "archive"], ["--endurance"], ["--history"], ["--sustain-seconds", "180"], ["--impact", "GOAL.md"]):
                with patch.object(sys, "argv", ["helper", "--target", name, *args]):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        code = workflow.main()
                result = json.loads(output.getvalue())
                self.assertEqual(code, 2 if args else 0)
                self.assertTrue(result["advisory_only"])
                self.assertFalse(result["device_authority"])
                self.assertEqual(result["device_actions"], 0)
                self.assertNotIn("events", result)
                self.assertNotIn("as_of", result)

    def test_endurance_handoff(self):
        def choose(state):
            return workflow.endurance_next([dict(kind="board"), dict(name="long", kind="vm", state="UNUSED",
                seconds=43210), dict(name="short", kind="vm", state=state, seconds=180)])
        self.assertIn("short", choose("UNUSED"))
        self.assertIn("long", choose("VERIFIED"))
        self.assertIn("Observe", choose("RUNNING"))
        for state in ("INTERRUPTED", "STOP_REQUESTED", "INCOMPLETE", "UNKNOWN"):
            self.assertIn("Never reissue", choose(state))

    def test_prebuild_comparison(self):
        cycle = SimpleNamespace(SUSTAIN_INIT={"example": 180})
        owner = SimpleNamespace(SERVICE_END=780, SECOND=1, SESSION_MAX_STEPS=256, LAN_LIMIT=65536)
        m4 = SimpleNamespace(WATCHDOG_SECONDS=2100)
        def compare(seconds):
            return workflow.profile(cycle, owner, m4, seconds, None)
        self.assertEqual(compare(180)["issues"], [])
        self.assertEqual(len(compare(43210)["issues"]), 3)
        self.assertEqual(compare(180)["checked"], "duration only")
        self.assertTrue(compare(360)["issues"])
        for value in [True, 0, -1]:
            with self.assertRaises(ValueError):
                compare(value)

    def test_missing_or_indirect_input(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            file = base / "file"
            file.write_bytes(b"record")
            alias = base / "alias"
            alias.symlink_to(file)
            self.assertEqual(workflow.local(file, base), file)
            for invalid in (alias, base / ".." / file.name, base.parent, Path("file")):
                with self.assertRaises(ValueError):
                    workflow.local(invalid, base)
            with self.assertRaises(ValueError):
                workflow.digest(file, 1)

    def test_direct_binding_map_and_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            folder = base / "workspace/public/src/device-action/bindings"
            folder.mkdir(parents=True)
            item = base / "control.py"
            item.write_text("pass")
            ref = dict(path=str(item), sha256=workflow.digest(item))
            session = folder / "s22plus_mainline_autonomous_session_v1_review.json"
            session.write_text(json.dumps(dict(sources=[ref])))
            terminal = folder / "terminal-review.json"
            terminal.write_text(json.dumps(dict(sources=[ref])))
            selector = folder / "s22plus_approved_terminal_persistent_current.json"
            selector.write_text(json.dumps(dict(review=dict(path=str(terminal), sha256=workflow.digest(terminal),
                                                             size=terminal.stat().st_size))))
            c = SimpleNamespace(ROOT=base, RUNBOOK="book.md",
                                records=SimpleNamespace(read=lambda p: json.loads(p.read_bytes())))
            rows = workflow.pin_impact(c, ["control.py", "book.md", "index.md"])
            self.assertEqual([r["references"] for r in rows], [["session", "terminal"], ["operator grant"], []])
            for invalid in ("../other", "workspace/private/secret", str(item)):
                with self.assertRaises(ValueError):
                    workflow.pin_impact(c, [invalid])
            item.write_text("changed")
            with self.assertRaises(ValueError):
                workflow.pin_impact(c, ["control.py"])


class Counts(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for key in ("remote", "executor"):
            self.event(key, "run-start", "STARTED", candidate="demo", qualification=1)
            self.event(key, "prepare", "PREPARED", task="same")
        self.event("executor", "dispatch", "STARTED", task="same")
        self.event("executor", "dispatch", "PROCESS_EXITED")
        self.event("executor", "close", "STOP_NO_HEALTHY_CLOSE")
        self.event("executor", "close", "CLOSED_HEALTHY", scientific_status="NO_PROOF")

    def event(self, key, stage, outcome, **detail):
        self.rows.append(dict(run_id=key, unix=len(self.rows), step=stage, result=outcome, detail=detail))

    def test_preparation_and_recovery_are_not_new_dispatches(self):
        totals = workflow.summarize(self.rows, [])
        self.assertEqual(totals["preparations"], 2)
        self.assertEqual(totals["paired_preparations"], 1)
        self.assertEqual(totals["dispatched"], 1)
        self.assertEqual(totals["closed_labels"], {"NO_PROOF": 1})
        self.rows[0]["detail"]["qualification"] = 2
        self.assertEqual(workflow.summarize(self.rows, [])["paired_preparations"], 0)

    def test_unresolved_or_duplicate(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[-1]], self.rows[:4] + self.rows[5:]):
            with self.assertRaises(ValueError):
                workflow.summarize(rows, [])

    def test_failures_count_once(self):
        vm = dict(name="vm", cls="vm", seconds=101, result="PASS")
        odin = dict(name="odin", cls="odin", result="FAIL")
        binding = dict(name="odin-binding", cls="odin", result="FAIL")
        q = dict(candidate="trial", manifest=dict(sha256="m"), ap=dict(sha256="a"),
                 steps=[vm, odin, binding], status="FAIL")
        result = workflow.summarize([], [q, dict(q, steps=[dict(vm, result="FAIL"), odin])])
        self.assertEqual(result["qualifications"], 2)
        self.assertEqual(result["distinct_inputs"], 1)
        self.assertEqual(result["first_failed_stage"], dict(vm=1, odin=1))
        self.assertEqual(result["vm_seconds_before_odin_failure"], 101)
        with self.assertRaises(ValueError):
            workflow.summarize([], [dict(q, status="PASS")])


if __name__ == "__main__":
    unittest.main()

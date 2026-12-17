"""No device or lease. Exercise the held catalog, time bounds and VM evidence."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
import tempfile
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT/"workspace/public/src/platform"
with patch.object(sys, "path", [str(PLATFORM/"controllers/fyg8_attended"),
                               str(PLATFORM/"soak12h"), *sys.path]), patch.dict(sys.modules):
    import attended
    import qualify_ram
    import review_soak as review
    import timeline
    import s22plus_soak12h_owner_v1 as owner
    from mainline.s22plus_root_handoff_h0 import m4_collect

reg = attended.m4.attended_registry


class Pending(unittest.TestCase):
    def test_review_staging_never_creates_a_live_task(self):
        name = "s22plus-v2-soak12h-review-fixture"
        image = dict(qualification="fixture")
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp).resolve()
            folder = root/"workspace/private/outputs"/name
            folder.mkdir(parents=True)
            catalog = root/reg.SOAK_CATALOG
            catalog.parent.mkdir(parents=True)
            stack.enter_context(patch.object(review, "ROOT", root))
            stack.enter_context(patch.object(review, "git", return_value=b"commit"))
            stack.enter_context(patch.object(review, "sources", return_value=(image, [], [], [])))
            stack.enter_context(patch.object(review, "pending_inputs", return_value=dict(N=image)))
            log = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            proposal = dict(sources=[], verdict=None)
            review.publish(folder/"index.json", dict(
                candidate_commit="commit", study=reg.SOAK_ID, contract_adopted=True,
                authority=False, state="PENDING_REVIEW", delivery=image["qualification"],
                catalog=review.publish(catalog, dict(study=reg.SOAK_ID)),
                shared_proposal=review.publish(folder/"diff", dict(fixture=True)),
                service=review.publish(folder/"service.json", proposal),
                terminal=review.publish(folder/"terminal.json", dict(proposal, worker_sources=[]))))
            review.pending(name, prepare=True)
            review.pending(name)
            self.assertEqual(len(set(log.getvalue().splitlines())), 1)
            state = json.loads(log.getvalue().splitlines()[0])
            self.assertEqual(state["state"], "PREPARED_PENDING_REVIEW")
            self.assertFalse(state["authority"] or state["readiness"])
            self.assertFalse((root/reg.SOAK_OWNER).exists())
            self.assertEqual({p.name for p in (folder/"task-1").iterdir()}, {"candidate.json", "pending.json"})
            with self.assertRaises(FileExistsError):
                review.pending(name, prepare=True)
            review.publish(folder/"task-1/grant.json", dict(fixture=True))
            with self.assertRaises(ValueError):
                review.pending(name)

    @patch.object(reg, "soak_adopted", return_value=False)
    def test_no_launch(self, _adoption):
        for mode in ("prepare", "inspect", "verify-readiness"):
            buf = io.StringIO()
            with patch.object(sys, "argv", ["attended.py", mode, "--study", reg.SOAK_ID]), \
                    patch.object(attended, "prepare", side_effect=AssertionError), \
                    patch.object(attended, "inspect", side_effect=AssertionError), \
                    contextlib.redirect_stdout(buf), self.assertRaises(SystemExit) as exit_code:
                attended.main()
            self.assertEqual(exit_code.exception.code, 2)
            status = json.loads(buf.getvalue())
            self.assertEqual(status["state"], "PENDING_CONTRACT")
            self.assertFalse(status["authority"])
            self.assertEqual(status["device_actions"], 0)
        with patch.object(attended, "verify_bridge", side_effect=AssertionError), self.assertRaises(ValueError):
            attended.registration(reg.SOAK_ID)

    def test_held_catalog_is_not_an_activation_switch(self):
        original = reg.read
        path = ROOT/reg.SOAK_CATALOG
        row = dict(original(path), ap=None, seal=None)
        for key, bad in (("target", "other"), ("after", row["station"]), ("station", row["after"]),
                         ("seal", "ab"*32), ("previous", "aa"*32), ("ap", row["after"]),
                         ("state", "READY"), ("grant_seconds", 2100), ("grant_seconds", 46500.0),
                         ("duration_seconds", 43201)):
            data = dict(row, **{key: bad})
            with self.subTest(key=key), patch.object(reg, "read", side_effect=lambda p: data if p == path else original(p)), \
                    self.assertRaises(ValueError):
                reg.pending_soak(attended.m4.LINK02, attended.m4.LISTENER)

    def test_sealed_and_unsealed(self):
        m4 = attended.m4
        original = reg.read
        path = ROOT/reg.SOAK_CATALOG
        row = original(path)
        for sealed in (False, True):
            data = dict(row, ap="aa"*32 if sealed else None, seal="bb"*32 if sealed else None)
            with patch.object(reg, "read", side_effect=lambda p: data if p == path else original(p)), \
                    patch.object(Path, "is_file", return_value=False):
                versions, _ = reg.load_soak(m4.Release, m4.LINK02, m4.LISTENER)
            self.assertEqual(bool(versions), sealed)
            if sealed:
                release = versions[reg.SOAK_ID]
                self.assertEqual(release.previous_owner, reg.SOAK_PRIOR_OWNER)
                self.assertNotEqual(release.owner, release.previous_owner)
                self.assertIsNone(release.previous)
                with patch.object(m4, "SOAK", versions):
                    self.assertTrue(set(reg.SOAK_SOURCES) <= set(m4.watchdog_sources(release)))
                    self.assertEqual(m4.watchdog_minutes(release), 720)
                    self.assertEqual(m4.watchdog_minutes(m4.LINK02[reg.LINK02_ID]), 10)

    def test_deferred_attendance_draft_has_both_anchors_and_current_pin(self):
        common = b"### One FYG8 RAM soak\n" + reg.SOAK_ID.encode()
        target = b"### FYG8 SOAK12H\n#one-fyg8-ram-soak " + reg.SOAK_ID.encode()
        old = b"soak12h-20261217-1"
        for data, valid in (([common, target, reg.digest(common).encode()], True),
                            ([common, target.replace(reg.SOAK_ID.encode(),old), reg.digest(common).encode()], False),
                            ([common, target, b"stale"], False),
                            ([common, b"", reg.digest(common).encode()], False)):
            with patch.object(reg, "read_bytes", side_effect=data):
                self.assertEqual(reg.soak_adopted(ROOT), valid)

    def test_departure_reserves_late_bite_and_refused_reentry(self):
        deadline = 46500*m4_collect.SECOND
        boundary = 893*m4_collect.SECOND
        m4_collect.check_budget(deadline, "departure", boundary, service_minutes=720)
        for kind, now in (("departure", boundary+1), ("reboot", 0), ("resume", 0)):
            with self.assertRaises(ValueError):
                m4_collect.check_budget(deadline, kind, now, service_minutes=720)

    def test_permit_has_no_new_owner_or_wider_deadline(self):
        ap = dict(sha256="ab"*32)
        grant = dict(opened_ns=5, deadline_ns=5+46500*owner.NS, recovery_mode="attended", operation_budget=1)
        for edit in ({}, dict(operation_budget=2), dict(recovery_mode="automatic"),
                     dict(deadline_ns=grant["deadline_ns"]+1)):
            with patch.object(owner.apt_release_owner, "binding", return_value=(dict(grant, **edit), 7)):
                args = (None, dict(N=dict(ap=ap)), dict(ap=ap, variant="SK02"))
                if edit:
                    with self.assertRaises(ValueError):
                        owner.active(*args)
                else:
                    self.assertEqual(owner.active(*args), 7)

    def test_operator_stop_before_traffic(self):
        with tempfile.TemporaryDirectory() as tmp:
            observer = owner.Observer(Path(tmp), bytes(32), Mock(), (), bytes(16))
            observer.stop_check()
            (Path(tmp)/"STOP").touch()
            stream = Mock()
            with self.assertRaises(ValueError):
                observer.connect(stream, 0)
            stream.connect.assert_not_called()

    def test_no_wrong_interface_or_peer(self):
        observer = object.__new__(owner.Observer)
        observer.routes = (("usb", 11, "source-u", "peer-u"), ("lan", 12, "source-l", "peer-l"))
        observer.watch = Mock()
        observer.stop_check = Mock()
        observer.ports = (8080, 8080, 2222)
        with patch.object(owner.socket, "if_nametoindex", side_effect=[11, 12, 12, 13]):
            for slot in (0, 1, 2):
                stream = Mock()
                observer.connect(stream, slot)
                _, _, ip, peer = observer.routes[int(slot != 0)]
                stream.bind.assert_called_once_with((ip, 0))
                stream.connect.assert_called_once_with((peer, observer.ports[slot]))
            stream = Mock()
            with self.assertRaises(ValueError):
                observer.connect(stream, 1)
            stream.connect.assert_not_called()

    def test_grant_headroom(self):
        old = timeline.estimate(45900, 0, 104)
        new = timeline.estimate(46500, 0, 104, grant=46500)
        self.assertEqual((old["spare"], new["spare"]), (353, 953))
        self.assertEqual((new["normal"], new["late_reset"]), (44570, 45547))
        self.assertFalse(new["device_authority"])
        self.assertFalse(timeline.estimate(46500, 3600, 104, grant=46500)["fits"])
        self.assertFalse(timeline.estimate(2100, 0, 104, grant=46500)["fits"])
        with self.assertRaises(ValueError):
            timeline.estimate(90000, 0, 104, grant=90000)

    def test_vm_receipts(self):
        cases = [f"RAM_CASE {i} {int(i==0)}" for i in range(22)]
        def raw(stamp=60000, values=cases):
            return ("\n".join([f"RAM_SWITCH {stamp}", *values, "RAM_DONE 22"])+"\n").encode()
        self.assertEqual(qualify_ram.verify(raw(), False)["refusals"], 21)
        for bad in (raw(59999), raw(105000), raw(values=cases[:-1]), raw(values=cases+cases),
                    raw(values=cases[:1]+["RAM_CASE 1 1"]+cases[2:]), raw()+b"RAM_FAIL 42\n"):
            with self.assertRaises(ValueError):
                qualify_ram.verify(bad, False)


if __name__ == "__main__":
    unittest.main()

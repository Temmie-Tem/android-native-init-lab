"""Host fixtures for the timed, same-port S20+ operator cue."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workspace/public/src/scripts/revalidation"))
import s20plus_g986n_tlmm_replug_f1 as runner

notice = runner.notice


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
    path.chmod(0o400)


class Replug(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runner.bind()
        cls.observer = runner.observer()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.usb = self.root / "usb"
        self.usb.mkdir()
        self.node = self.usb / "1-2"
        self.physical = self.root / "port"
        self.peer = self.root / "peer"
        for port in (self.physical, self.peer):
            port.mkdir()
            (port / "state").write_text("not attached\n")
        self.node.mkdir()
        (self.node / "port").symlink_to(self.physical)
        (self.physical / "device").symlink_to(self.node)
        (self.physical / "peer").symlink_to(self.peer)
        self.port_hash = hashlib.sha256(b"usb:1-2").hexdigest()
        self.port = notice.Port.bind(self.port_hash, self.usb)

    def detach(self):
        (self.physical / "device").unlink()
        (self.node / "port").unlink()
        self.node.rmdir()

    def test_complete_absence_only(self):
        self.assertFalse(self.port.empty())
        self.detach()
        self.assertTrue(self.port.empty())
        for port in (self.physical, self.peer):
            (port / "state").write_text("addressed\n")
            self.assertFalse(self.port.empty())
            (port / "state").write_text("not attached\n")
            (port / "device").symlink_to(self.root / "incomplete")
            self.assertFalse(self.port.empty())
            (port / "device").unlink()
        self.node.mkdir()
        self.assertFalse(self.port.empty())
        self.node.rmdir()
        (self.physical / "peer").unlink()
        self.assertFalse(self.port.empty())

    def fixture(self, completed, *, expires=None):
        run = self.root / "run-1000000000000000000"
        ticket = self.root / "ticket-1000000000000000000"
        run.mkdir()
        ticket.mkdir()
        guard = self.root / "guard"
        save(guard, dict(run_dir=str(run), version=runner.PROFILE,
                         candidate_sha256=runner.CANDIDATE, unresolved=True))
        outer = dict(profile=runner.PROFILE, run=str(run), candidate=runner.CANDIDATE,
                     original=runner.live.parent.ORIGINAL, health=dict(topology_sha256=self.port_hash),
                     issued=int(completed)-50, expires=int(completed)+850 if expires is None else expires)
        save(ticket/"prepared.json", outer)
        grant = hashlib.sha256((ticket/"prepared.json").read_bytes()).hexdigest()
        save(ticket/"accepted.json", dict(grant_sha256=grant, approved_at=int(completed)-30,
                  approval_sha256=hashlib.sha256((runner.PREFIX+grant).encode()).hexdigest()))
        tr = dict(at=datetime.fromtimestamp(completed, timezone.utc).isoformat(), version=runner.PROFILE,
                  binding_sha256="b"*64, kind="candidate", classification="odin_transfer_completed",
                  replay_permitted=False, host_process_quiescence_proved=True,
                  receipt=dict(returncode=0, ap=dict(sha256=runner.CANDIDATE)))
        save(run/"candidate-result.json", tr)
        intent = dict(binding_sha256="b"*64, topology_sha256=self.port_hash,
                      transfer_sha256=hashlib.sha256((run/"candidate-result.json").read_bytes()).hexdigest(),
                      start_us=int(completed*1e6))
        save(ticket/"acm-intent.json", intent)
        for p in (patch.object(runner, "RUN_ROOT", self.root), patch.object(runner.base, "RUN_ROOT", self.root),
                  patch.object(runner.owner, "GUARD", guard), patch.object(notice.Port, "bind", return_value=self.port)):
            p.start()
            self.addCleanup(p.stop)
        return run, ticket, intent

    def test_exact_owner_window_and_claim(self):
        run, ticket, intent = self.fixture(100)
        self.detach()
        grant = hashlib.sha256((ticket/"prepared.json").read_bytes()).hexdigest()
        with patch.object(time, "time", return_value=90):
            cue, valid, claim, _ = runner.setup(run, runner.PREFIX+grant)
        save(cue, intent)
        for now, allowed in ((114.999, False), (115, True), (119.999, True), (120, False), (150, False)):
            with patch.object(time, "time", return_value=now):
                self.assertEqual(valid(), allowed)
        with patch.object(time, "time", return_value=116):
            self.assertTrue(claim())
            with self.assertRaises(FileExistsError):
                claim()
            for name, folder in (("replug-selected.json",ticket), ("acm-raw.json",ticket), ("physical-rollback-intent.json",run)):
                flag = folder/name
                flag.touch()
                self.assertFalse(valid())
                flag.unlink()
            cue.unlink()
            save(cue, {**intent, "binding_sha256":"a"*64})
            self.assertFalse(valid())

    def test_transfer_before_expiry_cue_after_expiry(self):
        run, ticket, intent = self.fixture(100, expires=105)
        grant = hashlib.sha256((ticket/"prepared.json").read_bytes()).hexdigest()
        with patch.object(time, "time", return_value=90):
            cue, valid, _, _ = runner.setup(run, runner.PREFIX+grant)
        self.detach()
        save(cue, intent)
        with patch.object(time, "time", return_value=116):
            self.assertFalse(valid())

    def test_exact_sampling_loop(self):
        # The unchanged receiver continues after the cue. Never cue after tty selection.
        o = self.observer
        self.assertIs(o, runner.live.acm.observer())
        self.assertIs(runner.owner.terminal_verdict, runner.live.verdict)
        serial, banner = o.witness()
        self.assertEqual(len(banner), 83)
        self.assertTrue(o.finished(banner+b"\nY2Q5 "+serial[4:].encode()+b" 7bb\n",banner))
        self.assertFalse(o.finished(banner,banner))
        run,ticket,intent = self.fixture(100)
        for before, occupied, count in ((114,False,0),(116,False,1),(120,False,0),(116,True,0)):
            with patch.object(time,"time",return_value=before), patch.object(o,"offer") as offer, \
                 patch.object(o,"lookup",return_value=(None,"x") if occupied else None), \
                 patch.object(o,"mark_selected") as selected, patch.object(o,"live_guard",side_effect=OSError("end fixture")):
                o.sample(run,{},intent,time.monotonic()+.34)
                self.assertEqual(offer.call_count,count)
                self.assertEqual(selected.call_count, int(occupied))

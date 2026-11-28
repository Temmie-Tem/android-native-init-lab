"""Host-only check of the attended replug presentation and its foreground relay."""
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import unittest

import test_s20plus_g986n_connector_acm as fixtures
import test_s20plus_g986n_tlmm_replug_f1 as old
import s20plus_g986n_acm_nonce_chat_f1 as trial


def configure(root, pin):
    trial.bind()
    trial.base.RUN_ROOT = trial.nonce.replug.RUN_ROOT = root
    trial.owner.GUARD = root/"guard"
    connector = trial.nonce.prior
    connector.USB, connector.TYPEC, connector.TTY = root/"usb", root/"typec", root/"tty"
    connector.MAPPING_SHA = pin


class ChatCue(unittest.TestCase):
    def prepare_fixture(self):
        c = fixtures.ConnectorTest()
        c.setUp()
        self.addCleanup(c.doCleanups)
        self.connector = c
        self.pin = hashlib.sha256(json.dumps(asdict(c.routes), sort_keys=True, separators=(",", ":"),
                                             default=str).encode()).hexdigest()
        configure(c.root, self.pin)
        f = old.Replug()
        f.root, f.port_hash, f.port = c.root, c.topology, None
        self.completed = time.time()-15.1
        with patch.dict(old.Replug.fixture.__globals__, runner=trial.nonce.replug):
            self.run_dir, self.ticket, self.intent = f.fixture(self.completed)
        f.doCleanups()
        c.attach(c.fast, download=True)
        original = trial.nonce.replug.notice.Port.bind
        self.enterContext(patch.object(trial.nonce.replug.notice.Port, "bind", side_effect=lambda key: original(key, c.usb)))
        self.enterContext(patch.object(trial.nonce.replug, "calibrated_identity", return_value={"topology_sha256":c.topology}))
        grant = hashlib.sha256((self.ticket/"prepared.json").read_bytes()).hexdigest()
        cue, self.valid, self.claim, self.show = trial.nonce.prior.setup(self.run_dir, trial.PREFIX+grant)
        node = (c.fast/"device").resolve(strict=True)
        (c.fast/"device").unlink()
        (c.usb/node.name).unlink()
        (c.fast/"state").write_text("not attached\n")
        old.save(cue, self.intent)
        self.assertTrue(self.valid())
        self.assertTrue(self.claim())

    def relay(self):
        out = StringIO()
        with redirect_stdout(out):
            trial.await_chat(self.run_dir, limit=.12)
        return json.loads(out.getvalue())["status"]

    def test_eligibility(self):
        subprocess.run([sys.executable, "-B", __file__, "eligibility"], check=True, timeout=12)

    def eligibility(self):
        self.assertEqual(self.relay(), "NO_LIVE_REPLUG_CHAT_CUE")
        now = time.time()
        old.save(self.ticket/"replug-shown.json",dict(run=str(self.run_dir),at_unix=now))
        slow = self.connector.slow/"state"
        slow.write_text("addressed\n")
        self.assertEqual(self.relay(),"NO_LIVE_REPLUG_CHAT_CUE")
        slow.write_text("not attached\n")
        with patch.object(time,"time",return_value=now+7):
            self.assertEqual(self.relay(),"NO_LIVE_REPLUG_CHAT_CUE")
        for path in (self.ticket/"replug-prompt-closed.json", self.ticket/"replug-selected.json",self.ticket/"replug-operator-confirmed.json",
                     self.run_dir/"physical-rollback-intent.json"):
            old.save(path,{})
            self.assertEqual(self.relay(),"NO_LIVE_REPLUG_CHAT_CUE")
            path.unlink()
        self.assertEqual(self.relay(),trial.CUE)
        self.assertEqual(self.relay(),"NO_LIVE_REPLUG_CHAT_CUE")

    def desktop(self):
        notice = trial.nonce.replug.notice
        stop = threading.Event()
        helpers = {}
        def launch(args, **options):
            proc = subprocess.Popen(args, **options)
            helpers[Path(args[0]).name] = proc
            return proc
        original = notice.popup
        def test_popup(current, report, *, observing):
            original(current,report,observing=lambda: observing() and not stop.is_set(), test=True,spawn=launch)
        cmd = [sys.executable,"-B",__file__,"watch",str(self.run_dir),self.pin]
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as child:
            with patch.object(notice,"popup",side_effect=test_popup):
                thread = threading.Thread(target=self.show,args=(self.valid,))
                thread.start()
                try:
                    line = child.stdout.readline()
                    event = json.loads(line)
                    self.assertEqual(event["status"],trial.CUE)
                    self.assertLess(time.time()-event["at_unix"],3)
                    print(line.strip(),flush=True)
                    deadline = time.monotonic()+2
                    while time.monotonic()<deadline:
                        window=subprocess.run(["xwininfo","-name",notice.TITLE+" · 알림 시험"],capture_output=True)
                        if b"Map State: IsViewable" in window.stdout:
                            break
                        time.sleep(.03)
                    self.assertIn(b"Map State: IsViewable",window.stdout)
                    self.assertEqual(helpers["paplay"].wait(timeout=2),0)
                    mute=subprocess.check_output(["pactl","get-sink-mute","@DEFAULT_SINK@"],env=dict(os.environ,LC_ALL="C"))
                    self.assertEqual(mute.strip(),b"Mute: no")
                    self.assertEqual(child.wait(timeout=2),0)
                finally:
                    stop.set()
                    thread.join(3)
            self.assertTrue((self.ticket/"replug-prompt-closed.json").is_file())
            self.assertEqual(self.relay(),"NO_LIVE_REPLUG_CHAT_CUE")


if __name__ == "__main__" and sys.argv[1:2] == ["watch"]:
    run = Path(sys.argv[2])
    configure(run.parent, sys.argv[3])
    trial.await_chat(run,limit=5)
elif __name__ == "__main__" and sys.argv[1:2] in (["desktop"], ["eligibility"]):
    case = ChatCue()
    try:
        case.prepare_fixture()
        getattr(case,sys.argv[1])()
    finally:
        case.doCleanups()
elif __name__ == "__main__":
    unittest.main()

"""Host-only checks of the prospective S20+ observer and transport wiring."""
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

SCRIPTS = Path(__file__).resolve().parents[1]/"workspace/public/src/scripts/revalidation"
sys.path.insert(0,str(SCRIPTS))
import s20plus_g986n_cable_compare_f1 as trial


class CableOwner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trial.bind()

    def test_configured_transport(self):
        source = trial.nonce.observer_source()
        self.assertIn(trial.SCRIPT.name.encode(),source)
        self.assertEqual(source.count(b"fd = os.open(endpoint, os.O_RDWR"),1)
        self.assertIn(b"check_return(run,intent,now[1])",source)
        self.assertIn(b"min(remaining(intent), 70)",source)
        self.assertIn(b"select_return(run,intent,port,serial,completed)",source)
        self.assertEqual(trial.nonce.exchange.reply_frame(b"ready\nY2QC R test\n"),b"\nY2QC R test\n")
        self.assertEqual(trial.nonce.exchange.reply_frame(b"\nY2Q6 R test\n"),None)
        self.assertEqual(trial.nonce.pair()["candidate"]["ap"]["sha256"],trial.CANDIDATE)
        self.assertEqual(trial.postcheck.exercise(),7)

    def test_selection_requires_cue_empty_confirmation_and_changed_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            t=Path(directory)
            store=lambda p,name,v:(p/(name+".json")).write_text(json.dumps(v))
            intent={"topology_sha256":"fixture"}
            first="a"*64
            current=[first]
            connector=SimpleNamespace(superspeed=SimpleNamespace(vacant=lambda:True),
                                      usb2=SimpleNamespace(vacant=lambda:current[0] is None))
            obs=SimpleNamespace(ticket=lambda r:t,connector=lambda p:connector,
                    lookup=lambda p,s:("tty",current[0]) if current[0] else None,
                    live_guard=lambda r:None, base=SimpleNamespace(put=store),saved=lambda p:json.loads(p.read_bytes()),
                    sha=lambda b:hashlib.sha256(b).hexdigest(),canonical=lambda v:json.dumps(v).encode(),
                    offer=lambda r,i:store(t,"replug-offer",i),completion_time=lambda v:100)
            store(t,"candidate-result",{})
            def select():
                return trial.hook.selection(obs,t,intent,"fixture","build",100)
            with patch.object(trial.hook.time,"time",return_value=131),patch.object(trial.hook.time,"monotonic_ns",return_value=1):
                self.assertIsNone(select())
            self.assertIsNone(select())
            store(t,"replug-shown",dict(run=str(t),at_unix=132,monotonic_ns=2))
            self.assertIsNone(select())
            current[0]=None
            with patch.object(trial.hook.time,"monotonic_ns",return_value=3):
                self.assertIsNone(select())
            current[0]="b"*64
            self.assertIsNone(select())
            store(t,"replug-operator-confirmed",dict(run=str(t),at_unix=135,monotonic_ns=4))
            self.assertEqual(select(),("tty","b"*64))
            current[0]=first
            self.assertIsNone(select())

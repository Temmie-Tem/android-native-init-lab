"""Exact RAM/ACM observation path and physically cued host presentation controls."""
import io
import json
import os
from pathlib import Path
import pty
import sys
import tempfile
import hashlib
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"workspace/public/src/scripts/revalidation"))
import s20plus_g986n_tlmm_live_f1 as m


class LiveTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m.bind()
        cls.observer = m.parent.observer()

    def test_owner(self):
        self.assertIs(self.observer, m.acm.observer())
        self.assertIs(m.base.execute,m.acm.execute)
        self.assertIs(m.base.restore,m.acm.restore)
        self.assertIs(m.owner.terminal_verdict,m.verdict)
        self.assertEqual(m.owner.ACTIVATION,m.RUN_ROOT/"activation.json")
        self.assertEqual(m.pair()["candidate"]["ap"]["sha256"],m.CANDIDATE)
        self.assertTrue(m.calibrated_identity())
        self.assertEqual(m.stage.capture_options("mainline-return-scan")["stdout_maximum"],256)
        self.assertEqual(m.owner.effect_profile()["qualified_direction_reads"],173)
        self.assertIn("child_process",self.observer.launch.__code__.co_names)

    def test_split_banner_and_line_on_tty(self):
        o = self.observer
        serial,banner = o.witness()
        self.assertEqual(len(banner),83)
        for mask,expected in ((b"7bb",(True,True,True)),(b"047",(False,False,False))):
            line=b"\nY2Q5 "+serial[4:].encode()+b" "+mask+b"\n"
            self.assertEqual(len(line),43)
            master,slave=pty.openpty()
            synced=threading.Event();chunks=[]
            original=o.finished
            def finished(data, b):
                chunks.append(data)
                if data==banner:
                    synced.set()
                return original(data,b)
            def send():
                time.sleep(.04);os.write(master,banner)
                if synced.wait(1):
                    os.write(master,line[:-1]);time.sleep(.03);os.write(master,b"\n")
            sender=threading.Thread(target=send);sender.start()
            try:
                with patch.object(o,"finished",side_effect=finished):
                    data=o.bounded_read(slave,banner,time.monotonic()+2)
            finally:
                sender.join();os.close(master);os.close(slave)
            self.assertIn(banner,chunks)
            self.assertEqual(data,banner+line)
            facts=self.derive(data)["live_status"]
            self.assertEqual(tuple(facts[k] for k in ("gpio24_return","wait_completed","outer_return")),expected)

    def derive(self,data,after="a"*64,state="pid1_exact",stamp=2000000):
        o=self.observer;intent=dict(start_us=1000000,binding_sha256="c"*64)
        raw=dict(**intent,state=state,size=len(data),stream_hex=data.hex(),stream_sha256=o.sha(data),
                 endpoint_before="a"*64,endpoint_after=after,verified_us=stamp)
        return o.derive(raw,intent)

    def test_binding_and_partial(self):
        o=self.observer;serial,banner=o.witness()
        line=b"\nY2Q5 "+serial[4:].encode()+b" 7bb\n"
        for data in (banner,banner+line[:-1],banner+line.replace(b"7bb",b"73b"),
                     banner+line.replace(serial[4:].encode(),b"f"*32),
                     banner+line+line.replace(b"7bb",b"047")):
            self.assertIsNone(self.derive(data)["live_status"])
        for kw in (dict(after="b"*64),dict(stamp=181000000)):
            self.assertIsNone(self.derive(banner+line,state="unproved",**kw)["live_status"])
        self.assertFalse(o.finished(banner,banner))

    def test_fresh_cue_only(self):
        notice=m.notice
        cue=(json.dumps(dict(status="ENTER_PHYSICAL_DOWNLOAD_NOW",expires=1234))+"\n").encode()
        class Input:
            def __iter__(self):
                yield b'{"status":"CANDIDATE_ADMISSION_BOUND"}\n'
                yield cue
                yield cue
                event.wait(.15)
        for allowed in (True,False):
            event=threading.Event();calls=[]
            def show(current):
                calls.append(current());event.set()
            notice.relay(Input(),io.BytesIO(),lambda exp:allowed and exp==1234,threading.Event(),show)
            self.assertEqual(calls,[True] if allowed else [])

    def test_outer_cue_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            run=root/"run-1234567890123456789"
            ticket=root/"ticket-1234567890123456789"
            run.mkdir();ticket.mkdir()
            def save(path,data):
                path.write_text(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n")
                path.chmod(0o400)
            expires=int(time.time())+400
            arm=run/"physical-rollback-intent.json"
            save(arm,dict(version=m.PROFILE,branch="attended-entry-required",expires_unix=expires,
                          at="2000-01-01T00:00:00+00:00",baseline=dict(endpoint_count=0)))
            cue=ticket/"physical-cue.json"
            save(cue,dict(run=str(run),expires=expires,arm_sha256=hashlib.sha256(arm.read_bytes()).hexdigest()))
            guard=root/"guard"
            save(guard,dict(run_dir=str(run),version=m.PROFILE,candidate_sha256=m.CANDIDATE,unresolved=True))
            with patch.object(m,"RUN_ROOT",root),patch.object(m.base,"RUN_ROOT",root),patch.object(m.owner,"GUARD",guard):
                self.assertTrue(m.eligible(run,expires))
                marker=run/"physical-rollback-arrival.json";marker.touch()
                self.assertFalse(m.eligible(run,expires))
                marker.unlink()
                os.utime(cue,(1,1))
                self.assertFalse(m.eligible(run,expires))

    def test_slot_summary(self):
        reader=m.stage.reader
        result=reader.parse(0,b"RS5,2097136,1,2,2,0,0477bb\n",b"")
        self.assertEqual([r["outer_return"] for r in result["slot_reports"]],[False,True])
        for bad in (b"RS5,2097136,0,0,1,0,7bb\n",b"RS5,2097136,0,1,1,0,7ff\n",
                    b"RS5,2097136,0,257,1,0,7bb\n"):
            with self.assertRaises(ValueError):
                reader.parse(0,bad,b"")

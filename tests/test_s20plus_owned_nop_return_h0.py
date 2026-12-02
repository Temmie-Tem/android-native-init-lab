"""Exercise the inherited restore entrypoint against synthetic private journals, without device I/O."""
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"workspace/public/src/scripts/revalidation"),
                str(ROOT/"workspace/public/src/mainline/s20plus_y2q_h0")]
import s20plus_g986n_cstage_acm as obs
import s20plus_g986n_owned_nop_return_h0 as owned
import s20plus_g986n_ufs_link_f1 as transport
import s20plus_g986n_download_notice as notice
import tlmm_live_h0
import ufs_owned_board_wire as wire


def save(path, v):
    if path.exists():
        path.chmod(0o600)  # Synthetic fault injection only.
    path.write_bytes(obs.canonical(v))
    path.chmod(0o400)


class ReturnPath(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.configure(root)
        self.make_records()

    def configure(self, root):
        self.run = root/"run-1234567890123456789"
        self.ticket = root/"ticket-1234567890123456789"
        self.run.mkdir(exist_ok=True); self.ticket.mkdir(exist_ok=True)
        self.events = []
        self.presentation = SimpleNamespace(eligible=lambda run, expires: True, notice=SimpleNamespace(relay=notice.relay))
        self.engine = self.make_engine()
        self.original_restore = obs.base.restore
        self.base = obs.base
        self.guard = root/"guard.json"
        def set_field(o, name, val):
            self.stack.enter_context(patch.object(o, name, val, create=True))
        for o, name, val in [(obs, "RUN_ROOT", root), (self.base,"RUN_ROOT",root),
                             (obs, "PROFILE", owned.PROFILE), (obs, "CANDIDATE", owned.CANDIDATE),
                             (self.base,"PREFIX",owned.PREFIX), (self.base.OWNER,"GUARD",self.guard),
                             (self.base.OWNER,"engine",self.engine), (self.base,"get",lambda t,n:obs.saved(t/(n+".json"))),
                             (self.base,"put",lambda t,n,v:save(t/(n+".json"),v))]:
            set_field(o,name,val)
        self.header=root/"build-id.h"
        if not self.header.exists():
            self.header.write_text(f'#define Y2Q_BUILD_ID "{owned.BUILD[4:]}"\n')
        set_field(obs,"HEADER",self.header)
        set_field(obs,"HEADER_SHA",obs.sha(self.header.read_bytes()))
        self.serial,self.banner=obs.witness()
        set_field(obs,"finished",lambda raw,b: b==self.banner and tlmm_live_h0.acm(raw,self.serial,self.serial[4:]) is not None)
        set_field(obs,"completion_time",transport.nonce.replug.notice.completion_time)
        set_field(obs,"timely",transport.timely)
        # Substitute only the hardware-health prerequisite of base.accepted().
        set_field(self.base,"subject", lambda r: (obs.saved(self.ticket/"prepared.json"),
                                                 obs.sha((self.ticket/"prepared.json").read_bytes())))
        self.gate=owned.OwnedReturn(obs, transport.link_exchange(), wire)
        self.stack.enter_context(patch.object(self.base, "restore", self.original_restore))
        self.gate.wire_recovery(self.base,self.engine,self.presentation)

    def make_engine(self):
        def arm(run):
            self.events.append("arm")
            save(run/"physical-rollback-intent.json",dict(branch="attended-entry-required",
                 baseline=dict(endpoint_count=0), expires_unix=int(time.time())+120, confirmation_token="test"))
        def confirm(run, token):
            self.events.append("confirm")
            if self.presentation.eligible(run,int(time.time())+120):
                self.events.extend(["popup","sound"])
            return self.engine.rollback_from_arrival(run, {}, {})
        def dispatch(run, kind):
            self.events.append("send-"+kind)
            save(run/"rollback-intent.json", {"kind":kind})
        def adjudicate(run):
            self.events.append("finalize-only")
        return SimpleNamespace(arm_physical_rollback=arm, confirm_physical_rollback=confirm,
            enter_rollback_download=lambda *args:self.events.append("download"),
            rollback_from_arrival=lambda run,*args:self.engine.transfer_boot(run,"rollback"),
            transfer_boot=lambda run,kind:self.engine.execute_odin_exact(run,kind),execute_odin_exact=dispatch,
            finalize_resident=adjudicate, read_json=lambda p,n:obs.saved(p),
            digest=lambda v:obs.sha(obs.canonical(v)),resume_run=lambda r:self.events.append("resume"))

    def make_records(self):
        r,t=self.run,self.ticket
        epoch=int(time.time())-220
        self.start=epoch*1000000
        at=datetime.fromtimestamp(epoch,timezone.utc).isoformat()
        topology,generation="3"*64,"4"*64
        binding=dict(run_dir=str(r),version=owned.PROFILE,target=self.base.OWNER.TARGET,
                     endpoint=dict(topology_sha256=topology),expires_unix=epoch+800)
        key=obs.sha(obs.canonical(binding))
        save(r/"prepared.json",dict(binding=binding,binding_sha256=key))
        grant=dict(run=str(r), profile=owned.PROFILE,candidate=owned.CANDIDATE,original=owned.ORIGINAL,
                   issued=epoch-10,expires=epoch+800,health=dict(topology_sha256=topology))
        save(t/"prepared.json",grant)
        grant_hash=obs.sha(obs.canonical(grant))
        save(t/"accepted.json",dict(grant_sha256=grant_hash,approved_at=epoch-1,
                                    approval_sha256=obs.sha((owned.PREFIX+grant_hash).encode())))
        save(self.guard,dict(run_dir=str(r),version=owned.PROFILE,candidate_sha256=owned.CANDIDATE,unresolved=True))
        save(r/"candidate-intent.json",{})
        save(r/"candidate-observation.json",{})
        save(r/"candidate-result.json",dict(binding_sha256=key,classification="odin_transfer_completed",
             replay_permitted=False,receipt=dict(ap=dict(sha256=owned.CANDIDATE)),at=at))
        save(r/"candidate-observation-intent.json",dict(binding_sha256=key,timeout_seconds=180,at=at))
        intent=obs.intent_for(r,obs.saved(r/"prepared.json"))
        save(t/"acm-intent.json",intent)
        save(t/"replug-selected.json",intent)
        save(t/"auto-selection.json",dict(observation=intent,endpoint=generation,selected_us=self.start+1000000))
        ready=self.banner+b"\nY2Q5 "+self.serial[4:].encode()+b" 7bb\n"
        self.raw=dict(**intent,state="pid1_exact",size=len(ready),stream_hex=ready.hex(),stream_sha256=obs.sha(ready),
                      verified_us=self.start+3000000,endpoint_before=generation,endpoint_after=generation)
        save(t/"acm-raw.json",self.raw)
        challenge,query=wire.request(self.serial)
        self.prefix=b"\nY2Q7 R "+self.serial[4:].encode()+b" "+challenge+b" "
        self.request=dict(**intent,attachment="automatic-before-cue",confirmed_at=epoch+1,
                          grant_sha256=grant_hash,endpoint=generation,ready_hex=ready.hex(),
                          ready_sha256=obs.sha(ready),challenge=challenge.decode(),request_hex=query.hex())
        save(t/"nonce-intent.json",self.request)

    def reply(self, body, **changes):
        data=self.prefix+body+b"\n"
        raw=dict(intent_sha256=obs.sha(obs.canonical(self.request)),written=74,stream_hex=data.hex(),
                 stream_sha256=obs.sha(data),started_us=self.start+1500000,verified_us=self.start+2000000,
                 endpoint_after=self.request["endpoint"])
        save(self.ticket/"nonce-raw.json",dict(raw,**changes))

    def assert_held(self):
        captured=StringIO()
        with redirect_stdout(captured), self.assertRaises(owned.ReturnHeld):
            self.base.restore(self.run)
        self.assertEqual(captured.getvalue(),"")
        self.assertEqual(self.events,[])
        self.assertFalse(self.presentation.eligible(self.run,123))
        for effect,args in ((self.engine.arm_physical_rollback,()), (self.engine.confirm_physical_rollback,("test",)),
                            (self.engine.enter_rollback_download,({}, {}, "serial")), (self.engine.rollback_from_arrival,({}, {})),
                            (self.engine.transfer_boot,("rollback",)), (self.engine.execute_odin_exact,("rollback",))):
            with self.assertRaises(owned.ReturnHeld):
                effect(self.run,*args)
        self.assertEqual(self.events,[])

    def test_expiry_loss_and_resume(self):
        self.assertGreater(time.time()-self.start/1000000,180)
        (self.run/"candidate-observation.json").unlink()  # Process cut before the observation close.
        self.assert_held()
        self.assertTrue(self.guard.exists())
        self.assertFalse((self.ticket/"physical-cue.json").exists())
        # Re-open from the durable files; a saved arm/arrival is not NOP evidence.
        save(self.run/"physical-rollback-intent.json",{})
        save(self.run/"physical-rollback-arrival.json",{})
        self.assertTrue((self.ticket/"owned-return-hold.json").is_file())
        self.reply(b"nop-stopped 1")  # Even a later populated fixture cannot release the latch.
        subprocess.run([sys.executable, __file__, "--resume-fixture", str(self.run.parent)], check=True)
        self.gate=owned.OwnedReturn(obs,transport.link_exchange(),wire)
        with self.assertRaises(owned.ReturnHeld):
            self.gate.restore(self.run,self.original_restore,self.engine.finalize_resident)
        self.assert_held()

    def test_bad_receipts(self):
        for payload in (b"hold 1",b"hold 0",b"power 0",b"nop-stopped 0",b"timeout-hce-off 0"):
            self.reply(payload); self.assert_held()
            (self.ticket/"owned-return-hold.json").unlink()  # next independent synthetic fault
        for field,value in (("endpoint_after","5"*64),("written",73),("intent_sha256","0"*64)):
            self.reply(b"nop-stopped 1",**{field:value}); self.assert_held()
            (self.ticket/"owned-return-hold.json").unlink()
        for data in (self.prefix+b"nop-stopped", (self.prefix+b"nop-stopped 1\n")*2,
                     self.prefix.replace(self.request["challenge"].encode(),b"d"*32)+b"nop-stopped 1\n"):
            self.reply(b"",stream_hex=data.hex(),stream_sha256=obs.sha(data)); self.assert_held()
            (self.ticket/"owned-return-hold.json").unlink()

    def positive(self,body):
        self.reply(body)
        with redirect_stdout(StringIO()) as output:
            self.base.restore(self.run)
        self.assertIn("ENTER_PHYSICAL_DOWNLOAD_NOW",output.getvalue())
        self.assertEqual(self.events,["arm","confirm","popup","sound","send-rollback"])
        self.events.clear()
        self.base.restore(self.run)
        self.assertEqual(self.events,["finalize-only"])

    def test_success(self): self.positive(b"nop-stopped 1")
    def test_timeout(self): self.positive(b"timeout-hce-off 1")

    def test_buffered_download_cue_at_presentation(self):
        self.reply(b"hold 1")
        cue = b'{"status":"ENTER_PHYSICAL_DOWNLOAD_NOW","expires":123}\n'
        output = BytesIO()
        shown = []
        self.presentation.notice.relay([cue], output, lambda t:self.presentation.eligible(self.run,t),
                                      threading.Event(), show=lambda current:shown.append(True))
        self.assertEqual(output.getvalue(), b"")
        self.assertEqual(shown, [])
        self.reply(b"nop-stopped 1")
        self.presentation.notice.relay([cue], output, lambda t:self.presentation.eligible(self.run,t),
                                      threading.Event(), show=lambda current:None)
        self.assertEqual(output.getvalue(), cue)
        closed = threading.Event()
        closed.set()
        self.presentation.notice.relay([cue], output, lambda t:self.presentation.eligible(self.run,t),
                                      closed, show=lambda current:shown.append(True))
        self.assertEqual(output.getvalue(), cue)
        self.assertEqual(shown, [])

    def test_changed_between_cue_and_dispatch(self):
        self.reply(b"nop-stopped 1")
        self.assertTrue(self.presentation.eligible(self.run,123))
        self.reply(b"hold 1")
        with self.assertRaises(owned.ReturnHeld):
            self.engine.execute_odin_exact(self.run,"rollback")
        self.assertFalse(self.events)

    def test_foreign_run_and_transfer(self):
        self.reply(b"nop-stopped 1")
        transfer = self.run/"candidate-result.json"
        original = obs.saved(transfer)
        save(transfer, dict(original, receipt=dict(ap=dict(sha256="0"*64))))
        with self.assertRaises(owned.ReturnHeld):
            self.gate.require_return(self.run)
        save(transfer, original)
        guard = obs.saved(self.guard)
        save(self.guard, dict(guard, run_dir=str(self.run.parent/"another")))
        with self.assertRaises(owned.ReturnHeld):
            self.gate.require_return(self.run)
        self.assertEqual(self.events, [])

    def test_replug(self):
        t=self.ticket
        (t/"auto-selection.json").unlink()
        at=self.start/1000000
        for name,delta in (("replug-intent",30),("replug-shown",31),("replug-operator-confirmed",34)):
            save(t/(name+".json"),dict(run=str(self.run),at_unix=at+delta))
        save(t/"replug-offer.json",obs.saved(t/"acm-intent.json"))
        self.request.update(attachment="confirmed-replug",confirmed_at=at+34)
        save(t/"nonce-intent.json",self.request)
        self.raw["verified_us"]=self.start+36000000
        save(t/"acm-raw.json",self.raw)
        self.reply(b"nop-stopped 1",started_us=self.start+35000000,verified_us=self.start+35500000)
        self.assertEqual(self.gate.require_return(self.run),"nop-stopped")

def check_platform(path, compiler, emulator=()):
    (path/"linux").mkdir(exist_ok=True)
    (path/"linux/iommu.h").touch()
    exe = path/"board-adapter"
    subprocess.run([compiler,"-static","-std=gnu11","-O2","-Wall","-Wextra","-Werror","-I",path,
                    "-I",ROOT/"workspace/public/src/mainline/s20plus_y2q_h0/ufs-link",
                    Path(__file__).with_name("s20plus_ufs_owned_board_adapter.c"),"-o",exe],check=True)
    for case in ("ok","hold","shutdown","absent","identity","domain-changed","busy","version","mask","alloc-fail"):
        subprocess.run([*emulator,exe,case],check=True)


class BoardAdmission(unittest.TestCase):
    def test_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            check_platform(Path(tmp),"cc")


if __name__ == "__main__" and sys.argv[1:2] == ["--resume-fixture"]:
    t = ReturnPath()
    with ExitStack() as t.stack:
        t.configure(Path(sys.argv[2]))
        t.assert_held()

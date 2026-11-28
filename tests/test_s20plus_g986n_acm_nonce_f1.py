"""Exercise the nonce owner, isolated observation child, and packaged VM responder."""
from contextlib import ExitStack
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import socket
import subprocess
import sys
import termios
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"workspace/public/src/scripts/revalidation"
sys.path.insert(0, str(SCRIPTS))
EXP = ROOT/"workspace/private/analysis/s20plus-y2q-acm-nonce-h0-20261129"
RUN = "run-1111111111111111111"


def fixture_owner(root, pin):
    import s20plus_g986n_acm_nonce_f1 as owner
    owner.bind()
    owner.prior.USB, owner.prior.TYPEC, owner.prior.TTY = root/"usb", root/"typec", root/"tty"
    owner.prior.MAPPING_SHA = pin
    observer = owner.observer()
    observer.RUN_ROOT = owner.base.RUN_ROOT = root
    owner.replug.RUN_ROOT = root
    owner.owner.GUARD = root/"guard"
    owner.base.cal.runtime()
    return owner, observer


def child(root, pin):
    _, observer = fixture_owner(root, pin)
    assert not Path("/dev/bus/usb").exists()
    run = root/RUN
    prepared = observer.saved(run/"prepared.json")
    intent = observer.intent_for(run, prepared)
    # Supply the synthetic grant subject, keeping the actual saved acceptance and freshness checks.
    observer.base.subject = lambda r: (observer.saved(observer.ticket(r)/"prepared.json"),
        observer.sha((observer.ticket(r)/"prepared.json").read_bytes()))
    raw = observer.sample(run, prepared, intent, time.monotonic()+7)
    print(json.dumps([raw, observer.derive(raw, intent)]))


def bridge_vm(test, root, master, serial, banner, ticket):
    """Only the lab relay sees the simulated ttyACM0. The question comes from the real child."""
    sys.path.insert(0,str(ROOT/"workspace/public/src/mainline/s20plus_y2q_h0"))
    import verify_acm_nonce_h0 as vmtest
    out=root/"vm";out.mkdir()
    rd, build=vmtest.test_ramdisk(out)
    test.assertEqual(build,serial)
    tree=vmtest.fixture(out,anchor=True)
    cmd=vmtest.vm.qemu()+["-serial","stdio","-kernel",EXP/"usb-model-kernel/arch/arm64/boot/Image",
        "-dtb",tree,"-initrd",rd,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={vmtest.REFERENCE/'seed.ram'},addr={vmtest.vm.BASE-vmtest.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,env=vmtest.vm.ENV,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as guest:
        cap=vmtest.Capture(guest)
        try:
            cap.wait(lambda: vmtest.acm(bytes(cap.rx),serial,serial[4:]) is not None,15)
            test.assertIn(b"H0_ATTR speed=480",cap.log)
            test.assertFalse((ticket/"nonce-intent.json").exists())
            os.write(master,banner)
            time.sleep(.04)
            os.write(master,cap.rx[len(banner):])
            test.assertTrue(select.select([master],[],[],5)[0])
            query=os.read(master,512)
            test.assertEqual(len(query),74)
            test.assertEqual(json.loads((ticket/"nonce-intent.json").read_bytes())["request_hex"],query.hex())
            cap.send(query[:19]);cap.send(query[19:-1]);cap.send(query[-1:])
            import re
            pattern=rb"\nY2Q6 R [^\n]+\n"
            cap.wait(lambda: re.search(pattern,cap.rx),4)
            reply,=re.findall(pattern,cap.rx)
            nonce=query.split()[-1]
            test.assertEqual(vmtest.protocol.response(reply,serial,nonce)[0],0x7bb)
            os.write(master,reply[:-1]);time.sleep(.04);os.write(master,reply[-1:])
            return nonce, reply
        finally:
            guest.terminate()


@unittest.skipUnless((EXP/"exchange-ready/reply.bin").is_file(), "requires connector candidate")
class NonceTrial(unittest.TestCase):
    def test_attended_route(self):
        import test_s20plus_g986n_connector_acm as support
        fixture = support.ConnectorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root, topology = fixture.root, fixture.topology
        pin = hashlib.sha256(json.dumps(asdict(fixture.routes), sort_keys=True, separators=(",", ":"),
                                        default=str).encode()).hexdigest()
        m, o = fixture_owner(root, pin)
        self.assertIs(o, m.live.acm.observer())
        original = m.replug.notice.Port.bind
        self.enterContext(patch.object(m.replug.notice.Port, "bind", side_effect=lambda key: original(key, fixture.usb)))
        self.enterContext(patch.object(m.replug, "calibrated_identity", return_value={"topology_sha256":topology}))
        serial, banner = o.witness()
        fixture.serial = serial
        run, ticket = root/RUN, root/RUN.replace("run-", "ticket-")
        run.mkdir()
        ticket.mkdir()
        def save(path, obj):
            with path.open("xb") as stream:
                stream.write(o.canonical(obj))
            path.chmod(0o400)
        completed = time.time()-16
        instant = datetime.fromtimestamp(completed, timezone.utc).isoformat()
        binding = dict(endpoint=dict(topology_sha256=topology), run_dir=str(run), version=m.PROFILE, target=m.owner.TARGET,
                       expires_unix=int(completed)+860)
        key = o.sha(o.canonical(binding))
        prepared = dict(binding=binding,binding_sha256=key)
        outer = dict(profile=m.PROFILE, run=str(run), candidate=m.CANDIDATE, original=m.live.parent.ORIGINAL,
                     issued=int(completed)-40, expires=int(completed)+860, health=dict(topology_sha256=topology))
        grant = o.sha(o.canonical(outer))
        approval = m.PREFIX+grant
        save(run/"prepared.json", prepared)
        save(ticket/"prepared.json", outer)
        save(ticket/"accepted.json", dict(grant_sha256=grant,approved_at=int(completed)-10,approval_sha256=o.sha(approval.encode())))
        save(m.owner.GUARD, dict(run_dir=str(run), version=m.PROFILE, candidate_sha256=m.CANDIDATE, unresolved=True))
        save(run/"candidate-result.json", dict(binding_sha256=key, version=m.PROFILE, kind="candidate",
             classification="odin_transfer_completed", replay_permitted=False, host_process_quiescence_proved=True,
             receipt=dict(ap=dict(sha256=m.CANDIDATE),returncode=0), at=instant))
        save(run/"candidate-observation-intent.json", dict(binding_sha256=key,timeout_seconds=180,at=instant))
        intent = o.intent_for(run,prepared)
        save(ticket/"acm-intent.json", intent)
        fixture.attach(fixture.fast,download=True)
        _, valid, claim, _ = m.prior.setup(run,approval)
        o.offer(run,intent)
        self.assertFalse(valid())
        self.assertIsNone(o.lookup(topology,serial))
        # Download detach, single replug cue, USB2 arrival, original-connector Download return.
        def detach(port):
            node=(port/"device").resolve(strict=True)
            (port/"device").unlink()
            (fixture.usb/node.name).unlink()
            shutil.rmtree(node)
            (port/"state").write_text("not attached\n")
        detach(fixture.fast)
        (fixture.slow/"state").write_text("addressed\n")
        self.assertFalse(valid())
        (fixture.slow/"state").write_text("not attached\n")
        self.assertTrue(valid())
        original_checked = m.prior.checked_connector
        def select_during_port_check(top):
            pair = original_checked(top)
            save(ticket/"replug-selected.json", intent)
            return pair
        with patch.object(m.prior, "checked_connector", side_effect=select_during_port_check):
            self.assertFalse(valid())
        (ticket/"replug-selected.json").unlink()
        self.assertTrue(claim())
        with self.assertRaises(FileExistsError):
            claim()
        for name in ("replug-shown","replug-operator-confirmed"):
            save(ticket/(name+".json"), dict(run=str(run),at_unix=time.time()))
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        pts = Path(os.ttyname(slave))
        dev = pts.stat().st_rdev
        fixture.attach(fixture.slow,dev=f"{os.major(dev)}:{os.minor(dev)}")
        self.assertFalse(valid())
        class Devpts:
            def __truediv__(self, name):
                if name != "ttyACM1":
                    raise AssertionError(name)
                return pts
        self.enterContext(patch.object(o.tty_reader, "DEV_ROOT", Devpts()))
        with ExitStack() as stack:
            host, sock = socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
            stack.enter_context(host)
            stack.enter_context(sock)
            host.settimeout(6)
            args = m.base.view.command(observe=False)
            args[1:1] = ["--unshare-net"]
            args[args.index("--chdir"):args.index("--chdir")] = ["--bind",str(root),str(root)]
            args[-1:] = ["import sys; sys.path.insert(0,sys.argv[1]); from test_s20plus_g986n_acm_nonce_f1 import child,Path; child(Path(sys.argv[2]),sys.argv[3])",str(ROOT/"tests"),str(root),pin]
            with subprocess.Popen(args,stdin=sock,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                sock.close()
                o.open_for_child(host,run,approval)
                end=time.monotonic()+3
                while termios.tcgetattr(slave)[3] & termios.ICANON:
                    self.assertLess(time.monotonic(),end)
                    time.sleep(.005)
                nonce, response = bridge_vm(self, fixture.root, master, serial, banner, ticket)
                stdout,stderr=proc.communicate(timeout=8)
                self.assertEqual(proc.returncode,0,stderr)
        raw,result=json.loads(stdout)
        self.assertTrue(bytes.fromhex(raw["stream_hex"]).startswith(banner))
        matched = m.exchange.outcome(o,m.protocol(),run,raw)
        self.assertEqual((matched["state"],matched["value"],matched["reply_bytes"]),("matched","7bb",78))
        self.assertTrue(all(matched[k] for k in ("gpio24_return","wait_completed","outer_return")))
        stored = o.saved
        receipt = stored(ticket/"nonce-raw.json")
        def derived(*, stream=None, ready=raw, **fields):
            amended = dict(receipt, **fields)
            if stream is not None:
                amended.update(stream_hex=stream.hex(),stream_sha256=o.sha(stream))
            with patch.object(o,"saved",side_effect=lambda path: amended if path.name=="nonce-raw.json" else stored(path)):
                return m.exchange.outcome(o,m.protocol(),run,ready)
        self.assertEqual(derived(stream=response.replace(b"7bb",b"047"))["value"],"047")
        for probe in (dict(stream=response[:-1]), dict(stream=response+response),
                      dict(stream=response.replace(nonce,b"z"*32)), dict(written=73),
                      dict(endpoint_after="1"*64),dict(verified_us=raw["verified_us"]+1),
                      dict(ready=dict(raw,state="unproved"))):
            with self.subTest(fields=list(probe)):
                self.assertEqual(derived(**probe)["state"],"unproved")
        self.assertIs(m.owner.terminal_verdict,m.verdict)
        token=m.stage.CURRENT_RUN.set(run)
        try:
            for facts,outcome,passed in ((matched,"PROVED_ACM_NONCE_7BB_ORIGINAL_RETURNED",True),
                    (derived(stream=response.replace(b"7bb",b"047")),"OBSERVED_ACM_NONCE_OTHER_STATE_ORIGINAL_RETURNED",False),
                    (derived(stream=response[:-1]),"NO_PROOF_ACM_NONCE_ORIGINAL_RETURNED",False)):
                with patch.object(m,"proof",return_value=dict(roundtrip=facts)):
                    self.assertEqual(m.owner.terminal_verdict("odin_transfer_completed","NO_PROOF",True),(outcome,passed))
        finally:
            m.stage.CURRENT_RUN.reset(token)
        self.assertIn(nonce,response)
        self.assertFalse(select.select([master],[],[],.05)[0])
        # A persisted intent suppresses another write even with a fresh descriptor and valid readiness.
        o.ask_once(run,intent,slave,o.lookup(topology,serial),bytes.fromhex(raw["stream_hex"]),time.monotonic()+1)
        self.assertFalse(select.select([master],[],[],.05)[0])
        self.assertEqual(result,o.derive(raw,intent))
        self.assertEqual(result["state"],"pid1_exact")
        self.assertEqual(raw["endpoint_before"],raw["endpoint_after"])
        self.assertTrue(all(result["live_status"][k] is True for k in ("gpio24_return","wait_completed","outer_return")))
        detach(fixture.slow)
        fixture.attach(fixture.fast,download=True)
        self.assertIsNone(o.lookup(topology,serial))
        self.assertFalse(valid())


class RequestBoundary(unittest.TestCase):
    def test_conditions_at_the_one_write(self):
        import s20plus_g986n_nonce_exchange as io
        for case in ("unconfirmed","not-ready","new-generation","expired-at-write","short-write","failed-write"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);run=root/"run";ticket=root/"ticket"
                run.mkdir();ticket.mkdir()
                def put(directory,name,value):
                    with (directory/(name+".json")).open("x") as out:
                        json.dump(value,out)
                def saved(path):
                    return json.loads(path.read_bytes())
                start=time.time()-20
                intent=dict(binding_sha256="binding",topology_sha256="route")
                put(run,"candidate-result",{"at":start})
                expires=int(start)+10 if case=="expired-at-write" else int(start)+900
                put(run,"prepared",dict(binding_sha256="binding",binding=dict(expires_unix=expires)))
                for name in ("replug-offer","replug-selected"):
                    put(ticket,name,intent)
                for name,stamp in (("replug-intent",16),("replug-shown",16.1),("replug-operator-confirmed",18)):
                    if name=="replug-operator-confirmed" and case=="unconfirmed":
                        continue
                    put(ticket,name,dict(run=str(run),at_unix=start+stamp))
                base=SimpleNamespace(accepted=lambda r,fresh: (dict(expires=int(start)+900),"grant"),
                                     put=put,OWNER=SimpleNamespace(Stop=RuntimeError))
                obs=SimpleNamespace(witness=lambda:("serial",b"ready"),ticket=lambda r:ticket,
                    finished=lambda *args:case!="not-ready", saved=saved, completion_time=lambda tr:tr["at"],
                    timely=lambda earlier,later:15<=later-earlier<20,base=base,
                    lookup=lambda *args:(None,"different" if case=="new-generation" else "exact"),
                    tty_reader=SimpleNamespace(verify_descriptor=lambda *args:None,ObserverError=RuntimeError),
                    live_guard=lambda r:None,remaining=lambda i:30,sha=io.sha,canonical=lambda v:json.dumps(v).encode())
                proto=SimpleNamespace(request=lambda serial:(b"a"*32,b"x"*74))
                write=Mock(return_value=73,side_effect=OSError("cut") if case=="failed-write" else None)
                end=time.monotonic()+(.05 if case=="unconfirmed" else 1)
                with patch.object(io.os,"write",write):
                    io.exchange(obs,proto,run,intent,10,(None,"exact"),b"ready",end)
                    attempted=case in ("short-write","failed-write")
                    self.assertEqual(write.call_count,int(attempted))
                    if attempted:
                        receipt=saved(ticket/"nonce-raw.json")
                        self.assertIsNone(receipt["endpoint_after"])
                        self.assertEqual(receipt["written"],73 if case=="short-write" else None)
                        io.exchange(obs,proto,run,intent,10,(None,"exact"),b"ready",end)
                        self.assertEqual(write.call_count,1)


if __name__ == "__main__":
    unittest.main()

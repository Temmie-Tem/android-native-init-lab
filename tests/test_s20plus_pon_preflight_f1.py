"""Exercise the separate read-only PON owner with a virtual connector, hidden child and board PID 1."""
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
import termios
import threading
import time
import unittest
from unittest.mock import Mock, patch

import test_s20plus_g986n_connector_acm as fixtures
from test_s20plus_g986n_tlmm_replug_f1 import save
from test_s20plus_g986n_acm_nonce_f1 import RUN
import s20plus_g986n_pon_preflight_f1 as trial

ROOT = Path(__file__).resolve().parents[1]


def fixture(root, pin):
    trial.bind()
    m = trial.nonce
    m.prior.USB, m.prior.TYPEC, m.prior.TTY = root/"usb", root/"typec", root/"tty"
    m.prior.MAPPING_SHA = pin
    o = m.observer()
    o.RUN_ROOT = m.base.RUN_ROOT = m.replug.RUN_ROOT = root
    m.owner.GUARD = root/"guard"
    m.base.cal.runtime()
    return o


def child(root, pin):
    assert not Path("/dev/bus/usb").exists()
    o = fixture(root, pin)
    run = root/RUN
    prepared = o.saved(run/"prepared.json")
    intent = o.intent_for(run, prepared)
    o.base.subject = lambda r: (o.saved(o.ticket(r)/"prepared.json"),o.sha((o.ticket(r)/"prepared.json").read_bytes()))
    print(json.dumps(o.sample(run,prepared,intent,time.monotonic()+10)))


def virtual_exchange(test, case, master, banner, serial, ticket):
    import verify_acm_nonce_h0 as usb
    out=trial.EXP/("vm-"+case)
    cmd=usb.vm.qemu()+["-serial","stdio","-kernel",trial.EXP/"usb-model-kernel/arch/arm64/boot/Image",
        "-dtb",out/"virt.dtb","-initrd",out/"test-initrd.gz","-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda:usb.acm(bytes(cap.rx),serial,serial[4:]) is not None,15)
            os.write(master,cap.rx)
            test.assertTrue(select.select([master],[],[],5)[0])
            req=os.read(master,256)
            intent=json.loads((ticket/"nonce-intent.json").read_bytes())
            test.assertEqual(req,b"\nY2QP L "+serial[4:].encode()+b" "+intent["challenge"].encode()+b"\n")
            cap.send(req)
            cap.wait(lambda:re.search(rb"\nY2QP R [^\n]+\n",cap.rx),5)
            frame,=re.findall(rb"\nY2QP R [^\n]+\n",cap.rx)
            os.write(master,frame[:-1]);os.write(master,frame[-1:])
            return frame
        finally:
            guest.terminate()
            guest.wait(timeout=5)


class AttendedRoute(unittest.TestCase):
    def run_case(self, case):
        automatic = case.startswith("auto-")
        case = case.removeprefix("auto-")
        sys.path.insert(0, str(trial.nonce.live.SOURCE))
        expected=json.loads((trial.EXP/("vm-"+case)/"result.json").read_bytes())
        c=fixtures.ConnectorTest()
        c.setUp()
        self.addCleanup(c.doCleanups)
        root=c.root
        pin=hashlib.sha256(json.dumps(asdict(c.routes),sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
        o=fixture(root,pin)
        m=trial.nonce
        serial,banner=o.witness()
        c.serial=serial
        run,t=root/RUN,root/RUN.replace("run-","ticket-")
        run.mkdir();t.mkdir()
        self.enterContext(trial.base.exclusive(run))
        now=time.time()
        completed=now-(8 if automatic else 31)
        at=datetime.fromtimestamp(completed,timezone.utc).isoformat()
        binding=dict(endpoint=dict(topology_sha256=c.topology),run_dir=str(run),version=m.PROFILE,target=m.owner.TARGET,expires_unix=int(now)+800)
        key=o.sha(o.canonical(binding))
        outer=dict(profile=m.PROFILE,run=str(run),candidate=m.CANDIDATE,original=m.live.parent.ORIGINAL,
                   issued=int(now)-100,expires=int(now)+800,health=dict(topology_sha256=c.topology))
        grant=o.sha(o.canonical(outer));approval=m.PREFIX+grant
        save(run/"prepared.json",dict(binding=binding,binding_sha256=key))
        save(t/"prepared.json",outer)
        save(t/"accepted.json",dict(grant_sha256=grant,approved_at=int(completed)-1,approval_sha256=o.sha(approval.encode())))
        save(m.owner.GUARD,dict(run_dir=str(run),version=m.PROFILE,candidate_sha256=m.CANDIDATE,unresolved=True))
        save(run/"candidate-result.json",dict(binding_sha256=key,version=m.PROFILE,kind="candidate",
             classification="odin_transfer_completed",replay_permitted=False,host_process_quiescence_proved=True,
             receipt=dict(ap=dict(sha256=m.CANDIDATE),returncode=0),at=at))
        save(run/"candidate-observation-intent.json",dict(binding_sha256=key,timeout_seconds=180,at=at))
        intent=o.intent_for(run,o.saved(run/"prepared.json"))
        save(t/"acm-intent.json",intent)
        if not automatic:
            o.offer(run,intent)
            for name in ("replug-intent","replug-shown","replug-operator-confirmed"):
                save(t/(name+".json"),dict(run=str(run),at_unix=now))
        master,slave=os.openpty()
        self.addCleanup(os.close,master);self.addCleanup(os.close,slave)
        pts=Path(os.ttyname(slave));dev=pts.stat().st_rdev
        c.attach(c.slow,dev=f"{os.major(dev)}:{os.minor(dev)}")
        class Devpts:
            def __truediv__(self, name):
                if name!="ttyACM1":
                    raise ValueError(name)
                return pts
        with patch.object(o.tty_reader,"DEV_ROOT",Devpts()):
            host,sock=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
            with host,sock:
                host.settimeout(7)
                args=m.base.view.command(observe=False)
                args[1:1]=["--unshare-net"]
                args[args.index("--chdir"):args.index("--chdir")]=["--bind",str(root),str(root)]
                args[-1:]=["import sys; sys.path.insert(0,sys.argv[1]); from test_s20plus_pon_preflight_f1 import child, Path; child(Path(sys.argv[2]),sys.argv[3])",
                           str(ROOT/"tests"),str(root),pin]
                with subprocess.Popen(args,stdin=sock,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                    sock.close()
                    o.open_for_child(host,run,approval)
                    end=time.monotonic()+3
                    while termios.tcgetattr(slave)[3]&termios.ICANON:
                        self.assertLess(time.monotonic(),end)
                        time.sleep(.005)
                    frame=virtual_exchange(self,case,master,banner,serial,t)
                    stdout,stderr=proc.communicate(timeout=10)
                    self.assertEqual(proc.returncode,0,stderr)
        raw=json.loads(stdout)
        def outcome():
            return m.exchange.outcome(o,m.protocol(),run,raw)
        result=outcome()
        self.assertEqual(result["state"],"matched")
        self.assertEqual(result["link"], expected)
        self.assertEqual(result["attachment"],"automatic-before-cue" if automatic else "confirmed-replug")
        self.assertEqual(result["link"],expected)
        self.assertEqual(result["reply_bytes"],len(frame))
        with patch.object(m,"proof",return_value=dict(roundtrip=result)):
            token=m.stage.CURRENT_RUN.set(run)
            try:
                label,passed=m.owner.terminal_verdict("odin_transfer_completed","NO_PROOF",True)
                self.assertEqual(passed,expected["state"]=="snapshot")
                self.assertEqual(label,"OBSERVED_PON_CONFIGURATION_ORIGINAL_RETURNED" if passed else "PON_UNAVAILABLE_ORIGINAL_RETURNED")
            finally:
                m.stage.CURRENT_RUN.reset(token)
        receipt=o.saved(t/"nonce-raw.json")
        saved=o.saved
        def changed(stream,**overrides):
            value=dict(receipt,stream_hex=stream.hex(),stream_sha256=o.sha(stream),**overrides)
            with patch.object(o,"saved",side_effect=lambda path:value if path.name=="nonce-raw.json" else saved(path)):
                return outcome()["state"]
        for bad in (frame[:-1],frame+frame,frame.replace(b'Y2QP',b'Y2Q7')):
            self.assertEqual(changed(bad),"unproved")
        self.assertEqual(changed(frame,written=73),"unproved")
        self.assertEqual(changed(frame,endpoint_after="0"*64),"unproved")
        o.ask_once(run,intent,slave,o.lookup(c.topology,serial),bytes.fromhex(raw["stream_hex"]),time.monotonic()+1)
        self.assertFalse(select.select([master],[],[],.05)[0])

    def test_routes(self):
        for case in ("auto-dvdd","dvdd","auto-warm","warm","auto-unavailable","unavailable"):
            with self.subTest(case=case):
                subprocess.run([sys.executable,"-B",__file__,case],check=True,timeout=40)


if __name__=="__main__":
    check=AttendedRoute()
    try:
        check.run_case(sys.argv[1])
    finally:
        check.doCleanups()

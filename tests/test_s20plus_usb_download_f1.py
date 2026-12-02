"""Host-only wire checks. Actual packaged PID 1 and board handoff run in the VM suite."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"workspace/public/src/mainline/s20plus_y2q_h0/usb-control"))
from wire import Probe

class DownloadWire(unittest.TestCase):
    def test_fresh_bound_command(self):
        probe=Probe.fresh(b"1"*32)
        boot=b"2"*32
        frame=b" ".join((b"\nY2QD R",probe.build,probe.nonce,boot,b"usb-readback"))+b"\n"
        key=b"3"*32
        self.assertEqual(probe.download(frame,key),b" ".join((b"\nY2QD D",probe.build,probe.nonce,boot,key))+b"\n")
        for invalid in (frame[:-1],frame+frame,frame.replace(probe.nonce,b"4"*32),frame.replace(b"usb-readback",b"OK")):
            with self.assertRaises(ValueError):
                probe.download(invalid,key)

# Use the previous connector and source-view fixture with this owner's exact
# Q/R/D wire. Bind only the fake children to the synthetic ticket/connector.
def child(root,pin):
    from unittest.mock import patch
    import json,time
    import test_s20plus_pon_preflight_f1 as inherited
    import s20plus_g986n_usb_download_f1 as trial
    with patch.object(inherited,"trial",trial):
        obs=inherited.fixture(root,pin)
        run=root/inherited.RUN
        prep=obs.saved(run/"prepared.json")
        obs.base.subject=lambda r:(obs.saved(obs.ticket(r)/"prepared.json"),
                                   obs.sha((obs.ticket(r)/"prepared.json").read_bytes()))
        print(json.dumps(obs.sample(run,prep,obs.intent_for(run,prep),time.monotonic()+10)))


class AttendedOwner(unittest.TestCase):
    def test_effect_and_recovery(self):
        import subprocess
        subprocess.run([sys.executable,"-B",__file__,"owner"],check=True,timeout=32)


def owner_fixture():
    import hashlib,json,os,select,socket,subprocess,termios,time
    from datetime import datetime, timezone
    from dataclasses import asdict
    from unittest.mock import patch
    import test_s20plus_pon_preflight_f1 as inherited
    import s20plus_g986n_usb_download_f1 as trial
    test=unittest.TestCase()
    connector=inherited.fixtures.ConnectorTest()
    connector.setUp()
    try:
        root=connector.root
        pin=hashlib.sha256(json.dumps(asdict(connector.routes),sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
        with patch.object(inherited,"trial",trial):
            obs=inherited.fixture(root,pin)
        m=trial.nonce
        serial,banner=obs.witness()
        connector.serial=serial
        run=root/inherited.RUN
        ticket=root/inherited.RUN.replace("run-","ticket-")
        run.mkdir();ticket.mkdir()
        test.enterContext(trial.base.exclusive(run))
        ts=time.time()-3
        at=datetime.fromtimestamp(ts,timezone.utc).isoformat()
        binding=dict(endpoint=dict(topology_sha256=connector.topology),run_dir=str(run),version=m.PROFILE,target=m.owner.TARGET,expires_unix=int(ts)+800)
        digest=obs.sha(obs.canonical(binding))
        outer=dict(profile=m.PROFILE,run=str(run),candidate=m.CANDIDATE,original=m.live.parent.ORIGINAL,
                   issued=int(ts)-10,expires=int(ts)+800,health=dict(topology_sha256=connector.topology))
        grant=obs.sha(obs.canonical(outer));approval=m.PREFIX+grant
        save=inherited.save
        save(run/"prepared.json",dict(binding=binding,binding_sha256=digest))
        save(ticket/"prepared.json",outer)
        save(ticket/"accepted.json",dict(grant_sha256=grant,approved_at=int(ts)-1,approval_sha256=obs.sha(approval.encode())))
        save(m.owner.GUARD,dict(run_dir=str(run),version=m.PROFILE,candidate_sha256=m.CANDIDATE,unresolved=True))
        save(run/"candidate-result.json",dict(binding_sha256=digest,version=m.PROFILE,kind="candidate",
             classification="odin_transfer_completed",replay_permitted=False,host_process_quiescence_proved=True,
             receipt=dict(ap=dict(sha256=m.CANDIDATE),returncode=0),at=at))
        save(run/"candidate-observation-intent.json",dict(binding_sha256=digest,timeout_seconds=180,at=at))
        intent=obs.intent_for(run,obs.saved(run/"prepared.json"))
        save(ticket/"acm-intent.json",intent)
        master,slave=os.openpty()
        test.addCleanup(os.close,master);test.addCleanup(os.close,slave)
        pts=Path(os.ttyname(slave));dev=pts.stat().st_rdev
        connector.attach(connector.slow,dev=f"{os.major(dev)}:{os.minor(dev)}")
        class Devpts:
            def __truediv__(self,name):
                if name!="ttyACM1": raise ValueError(name)
                return pts
        with patch.object(obs.tty_reader,"DEV_ROOT",Devpts()):
            host,sock=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
            with host,sock:
                host.settimeout(6)
                cmd=m.base.view.command(observe=False)
                cmd[1:1]=["--unshare-net"]
                i=cmd.index("--chdir")
                cmd[i:i]=["--bind",str(root),str(root)]
                cmd[-1:]=["import sys;sys.path.insert(0,sys.argv[1]);from test_s20plus_usb_download_f1 import child,Path;child(Path(sys.argv[2]),sys.argv[3])",str(Path(__file__).parent),str(root),pin]
                with subprocess.Popen(cmd,stdin=sock,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                    sock.close();obs.open_for_child(host,run,approval)
                    until=time.monotonic()+4
                    while termios.tcgetattr(slave)[3]&termios.ICANON:
                        test.assertLess(time.monotonic(),until);time.sleep(.01)
                    # Two real ready lines from the exact packaged RAM PID 1.
                    data=(trial.EXP/"vm-final/routed/rx.bin").read_bytes()
                    os.write(master,data[:data.index(b"\nY2QD R ")])
                    test.assertTrue(select.select([master],[],[],5)[0],"query missing")
                    query=os.read(master,256)
                    nonce=obs.saved(ticket/"nonce-intent.json")["challenge"].encode()
                    probe=Probe(serial[4:].encode(),nonce)
                    test.assertEqual(query,probe.query())
                    frame=b" ".join((b"\nY2QD R",probe.build,nonce,b"d"*32,b"usb-readback"))+b"\n"
                    os.write(master,frame)
                    test.assertTrue(select.select([master],[],[],5)[0],"control missing")
                    control=os.read(master,256)
                    test.assertEqual(hashlib.sha256(control).hexdigest(),obs.saved(ticket/"download-command-intent.json")["packet_sha256"])
                    test.assertEqual(control,probe.download(frame,trial.return_key()))
                    raw,err=proc.communicate(timeout=5)
                    test.assertEqual(proc.returncode,0,err)
        test.assertEqual(json.loads(raw)["state"],"pid1_exact")
        with patch.object(obs.base,"subject",side_effect=lambda r:(outer,grant)):
            test.assertTrue(trial.proved(run))
            # An uncertain result cannot generate another control request.
            result=obs.saved(ticket/"download-command-result.json")
            with patch.object(obs,"saved",side_effect=lambda p:dict(result,written=1) if p.name=="download-command-result.json" else json.loads(p.read_bytes())):
                test.assertFalse(trial.proved(run))
            trial.control.dispatch(trial,obs,run,slave,{},time.monotonic()+1)
            test.assertFalse(select.select([master],[],[],.05)[0])
    finally:
        test.doCleanups();connector.doCleanups()

if __name__=="__main__" and sys.argv[1:]==["owner"]:
    owner_fixture()

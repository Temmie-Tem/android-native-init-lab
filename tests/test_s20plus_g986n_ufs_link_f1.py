"""Exercise the UFS owner through its USB-hidden child and an ARM64 virtual ACM."""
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
import s20plus_g986n_ufs_link_f1 as trial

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


def virtual_exchange(test, root, case, master, banner, serial, ticket, cells):
    sys.path.insert(0,str(trial.nonce.live.SOURCE))
    import verify_acm_nonce_h0 as usb
    usb.EXP = trial.EXP
    out=root/"vm"
    out.mkdir()
    ramdisk,build=usb.test_ramdisk(out)
    test.assertEqual(build,serial)
    dt=usb.fixture(out,anchor=True)
    names=["samsung,y2q","linux,dummy-virt","lab,y2q-pci-model"]
    subprocess.run(["fdtput","-ts",dt,"/","compatible",*names],check=True)
    if cells is not None:
        subprocess.run(["fdtput", "-tx", dt, "/", "lab,y2q-local-get",
                        *(format(value, "x") for value in cells)], check=True)
    cmd=usb.vm.qemu()+["-serial","stdio","-kernel",trial.EXP/"usb-model-kernel/arch/arm64/boot/Image",
        "-dtb",dt,"-initrd",ramdisk,"-append","console=ttyAMA0 rdinit=/lab-start cpuidle.off=1",
        "-device",f"loader,file={usb.REFERENCE/'seed.ram'},addr={usb.vm.BASE-usb.vm.GUARD:#x},force-raw=on"]
    if case!="absent":
        cmd.extend(["-device","ufs,id=y2qufs,addr=02.0,serial=y2q-h0"])
    for event in ("ufs_process_uiccmd","ufs_process_db","ufs_process_req","ufs_exec_scsi_cmd","ufs_exec_nop_cmd","ufs_exec_query_cmd"):
        cmd.extend(["-trace","enable="+event])
    log=out/"trace"
    with log.open("wb") as err, subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,env=usb.vm.ENV) as guest:
        cap=usb.Capture(guest)
        try:
            cap.wait(lambda:usb.acm(bytes(cap.rx),serial,serial[4:]) is not None,12)
            test.assertIn(b"H0_ATTR speed=480",cap.log)
            os.write(master,banner)
            os.write(master,cap.rx[len(banner):])
            test.assertTrue(select.select([master],[],[],5)[0])
            q=os.read(master,512)
            request=json.loads((ticket/"nonce-intent.json").read_bytes())
            test.assertEqual(q,bytes.fromhex(request["request_hex"]))
            test.assertEqual(q,b"\nY2Q7 L "+serial[4:].encode()+b" "+request["challenge"].encode()+b"\n")
            cap.send(q[:18]);cap.send(q[18:-1]);cap.send(q[-1:])
            pattern=rb"\nY2Q7 R [^\n]+\n"
            cap.wait(lambda:re.search(pattern,cap.rx),5)
            frame,=re.findall(pattern,cap.rx)
            os.write(master,frame[:-1]);time.sleep(.03);os.write(master,frame[-1:])
        finally:
            guest.terminate()
            guest.wait(timeout=5)
    events=[s for s in log.read_text().splitlines() if s.startswith("ufs_")]
    native_trace = ["ufs_process_uiccmd uiccmd 0x1, ucmdarg1 0x410000, ucmdarg2 0x0, ucmdarg3 0x0"]
    test.assertEqual(events, native_trace if case == "native-get" else [])
    trace = re.findall(rb"GET_(IS|WRITE) ([0-9a-f]+)(?: ([0-9a-f]+))?", cap.log)
    for index, (kind, reg, value) in enumerate(trace):
        if kind == b"WRITE" and int(reg, 16) == 0x90:
            test.assertEqual(int(value, 16), 1)
            test.assertEqual(trace[index-1], (b"IS", b"00000000", b""))
    return frame


class Visibility(unittest.TestCase):
    def test_cue_claim_and_selection_are_exclusive(self):
        for order in ("auto-wins", "cue-wins"):
            subprocess.run([sys.executable, "-B", __file__, order], check=True, timeout=10)
        for delta, expected in [(29.999, False), (30, True), (34.999, True), (35, False)]:
            self.assertEqual(trial.timely(100, 100 + delta), expected)

    def exercise_selection_order(self, automatic_first):
        c = fixtures.ConnectorTest()
        c.setUp()
        try:
            pin = hashlib.sha256(json.dumps(asdict(c.routes), sort_keys=True, separators=(",", ":"),
                                            default=str).encode()).hexdigest()
            obs = fixture(c.root, pin)
            run = c.root / RUN
            run.mkdir()
            ticket = c.root / RUN.replace("run-", "ticket-")
            ticket.mkdir()
            intent = {"binding_sha256": "a"*64}
            save(ticket/"acm-intent.json", intent)
            self.enterContext(trial.base.exclusive(run))
            entered, release = threading.Event(), threading.Event()
            def valid():
                entered.set()
                if not release.wait(2):
                    raise TimeoutError("fixture release")
                return not (ticket/"replug-selected.json").exists()
            def claim():
                save(ticket/"replug-intent.json", {"run": str(run)})
                return True
            with patch.object(trial, "replug_setup", return_value=(None, valid, claim, None)):
                _, _, cued, _ = trial.setup(run, "fixture")
                claims = []
                cue = threading.Thread(target=lambda: claims.append(cued()))
                if automatic_first:
                    obs.mark_selected(run, intent, "generation")
                cue.start()
                self.assertTrue(entered.wait(2))
                if not automatic_first:
                    selected = threading.Thread(target=obs.mark_selected, args=(run, intent, "generation"))
                    selected.start()
                release.set()
                cue.join(3)
                if not automatic_first:
                    selected.join(3)
                    self.assertFalse(selected.is_alive())
                self.assertEqual(claims, [not automatic_first])
                self.assertTrue((ticket/"replug-selected.json").is_file())
                self.assertEqual((ticket/"auto-selection.json").exists(), automatic_first)
                self.assertEqual((ticket/"replug-intent.json").exists(), not automatic_first)
        finally:
            c.doCleanups()

    def test_invisible_or_closed_window_never_announces_replug(self):
        for visible in (False, True):
            with self.subTest(visible=visible):
                eligible = True
                def display_check(pid, title):
                    nonlocal eligible
                    eligible = False
                    return visible
                window = Mock(pid=42)
                window.poll.return_value = None
                spawn, report = Mock(return_value=window), Mock()
                with patch.object(trial, "window_visible", side_effect=display_check):
                    with self.assertRaises(ValueError):
                        trial.popup(lambda:eligible,report,observing=lambda:True,test=True,spawn=spawn)
                self.assertEqual(spawn.call_count,1)
                report.assert_not_called()
                window.kill.assert_called_once()


class AttendedRoute(unittest.TestCase):
    def run_case(self, case):
        automatic = case.startswith("auto-")
        case = case.removeprefix("auto-")
        sys.path.insert(0, str(trial.nonce.live.SOURCE))
        from verify_ufs_local_get_h0 import CASES
        cells, expected = CASES[case]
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
                args[-1:]=["import sys; sys.path.insert(0,sys.argv[1]); from test_s20plus_g986n_ufs_link_f1 import child, Path; child(Path(sys.argv[2]),sys.argv[3])",
                           str(ROOT/"tests"),str(root),pin]
                with subprocess.Popen(args,stdin=sock,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                    sock.close()
                    o.open_for_child(host,run,approval)
                    end=time.monotonic()+3
                    while termios.tcgetattr(slave)[3]&termios.ICANON:
                        self.assertLess(time.monotonic(),end)
                        time.sleep(.005)
                    frame=virtual_exchange(self,root,case,master,banner,serial,t,cells)
                    stdout,stderr=proc.communicate(timeout=10)
                    self.assertEqual(proc.returncode,0,stderr)
        raw=json.loads(stdout)
        def outcome():
            return m.exchange.outcome(o,m.protocol(),run,raw)
        result=outcome()
        self.assertEqual(result["state"],"matched")
        self.assertEqual(result["link"], expected)
        sampled = expected["state"] == "attributes"
        self.assertEqual(result["attachment"], "automatic-before-cue" if automatic else "confirmed-replug")
        if automatic:
            self.assertFalse((t/"replug-shown.json").exists())
            self.assertFalse((t/"replug-operator-confirmed.json").exists())
            selection = o.saved(t/"auto-selection.json")
            for change in ({"endpoint":"foreign"}, {"selected_us":0}, {"observation":{}}):
                def changed(path):
                    return dict(selection, **change) if path.name=="auto-selection.json" else o.base.get(path.parent,path.stem)
                with patch.object(o,"saved",side_effect=changed):
                    self.assertEqual(outcome()["state"],"unproved")
            # A conflicting cue claim disqualifies any saved automatic outcome.
            save(t/"replug-intent.json",dict(run=str(run),at_unix=now))
            self.assertEqual(outcome()["state"],"unproved")
            (t/"replug-intent.json").unlink()  # synthetic ticket inside the fixture only
        self.assertEqual(result["reply_bytes"],len(frame))
        if sampled:
            self.assertEqual(result["reply_bytes"], 149)
            self.assertEqual(expected["issued"], 7)
        else:
            self.assertNotIn("tx_gear", result["link"])
        with patch.object(m,"proof",return_value=dict(roundtrip=result)):
            token=m.stage.CURRENT_RUN.set(run)
            try:
                label,passed=m.owner.terminal_verdict("odin_transfer_completed","NO_PROOF",True)
                self.assertEqual(passed, sampled)
                if sampled:
                    expected_label = "PROVED_UFS_LOCAL_GET_ATTRIBUTES"
                elif expected["state"] == "stop":
                    expected_label = "OBSERVED_UFS_LOCAL_GET_" + expected["reason"].upper()
                else:
                    expected_label = "OBSERVED_UFS_" + expected["state"].upper().replace("-", "_")
                self.assertEqual(label, expected_label + "_ORIGINAL_RETURNED")
            finally:
                m.stage.CURRENT_RUN.reset(token)
        receipt=o.saved(t/"nonce-raw.json"); stored=o.saved
        def amended(stream,**fields):
            altered=dict(receipt,stream_hex=stream.hex(),stream_sha256=o.sha(stream),**fields)
            with patch.object(o,"saved",side_effect=lambda path:altered if path.name=="nonce-raw.json" else stored(path)):
                return outcome()["state"]
        challenge=stored(t/"nonce-intent.json")["challenge"].encode()
        for stream in (frame[:-1],frame+frame,frame.replace(challenge,b"X"*32),frame.replace(b"Y2Q7",b"Y2Q6")):
            self.assertEqual(amended(stream),"unproved")
        if sampled:
            prefix, payload = frame.split(b" m7 ", 1)
            for bad in (prefix+b" m6 "+payload, prefix+b" m7 00000420 "+payload.split(b" ",1)[1],
                        frame.rsplit(b" ", 1)[0] + b"\n", frame[:-1] + b"0\n"):
                self.assertEqual(amended(bad), "unproved")
        self.assertEqual(amended(frame,written=73),"unproved")
        self.assertEqual(amended(frame,endpoint_after="0"*64),"unproved")
        o.ask_once(run,intent,slave,o.lookup(c.topology,serial),bytes.fromhex(raw["stream_hex"]),time.monotonic()+1)
        self.assertFalse(select.select([master],[],[],.05)[0])

    def test_isolated_runs(self):
        for case in ("auto-h8", "h8", "auto-asymmetric", "asymmetric", "auto-first-get-wakes",
                     "fsm-changed", "delayed", "auto-sticky", "sticky", "reasserted-before-issue",
                     "auto-timeout", "native-get", "auto-native-get", "seventh-error", "auto-uic-error",
                     "hibern8-exit", "auto-run-lost", "doorbell", "auto-auto-h8", "absent"):
            with self.subTest(case=case):
                subprocess.run([sys.executable,"-B",__file__,case],check=True,timeout=35)


if __name__ == "__main__":
    case = AttendedRoute()
    try:
        if sys.argv[1] in ("auto-wins", "cue-wins"):
            race = Visibility()
            try:
                race.exercise_selection_order(sys.argv[1] == "auto-wins")
            finally:
                race.doCleanups()
        else:
            case.run_case(sys.argv[1])
    finally:
        case.doCleanups()

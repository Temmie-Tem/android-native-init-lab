"""Run the new opener and its separate USB-hidden observation child on a PTY."""
from contextlib import ExitStack
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import termios
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/"workspace/public/src/scripts/revalidation"
sys.path.insert(0, str(SCRIPTS))
EXP = ROOT/"workspace/private/analysis/s20plus-y2q-tlmm-connector-h0-20261129"
RUN = "run-1111111111111111111"


def fixture_owner(root, pin):
    import s20plus_g986n_tlmm_connector_f1 as owner
    owner.bind()
    owner.USB, owner.TYPEC, owner.TTY = root/"usb", root/"typec", root/"tty"
    owner.MAPPING_SHA = pin
    observer = owner.observer()
    observer.RUN_ROOT = owner.base.RUN_ROOT = root
    owner.prior.RUN_ROOT = root
    owner.owner.GUARD = root/"guard"
    owner.base.cal.runtime()
    return owner, observer


def child(root, pin):
    _, observer = fixture_owner(root, pin)
    assert not Path("/dev/bus/usb").exists()
    run = root/RUN
    prepared = observer.saved(run/"prepared.json")
    intent = observer.intent_for(run, prepared)
    raw = observer.sample(run, prepared, intent, time.monotonic()+5)
    print(json.dumps([raw, observer.derive(raw, intent)]))


@unittest.skipUnless((EXP/"usb-acm-only/received.bin").is_file(), "requires connector candidate")
class ConnectorTrial(unittest.TestCase):
    def test_attended_route(self):
        import test_s20plus_g986n_connector_acm as support
        fixture = support.ConnectorTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root, topology = fixture.root, fixture.topology
        pin = hashlib.sha256(json.dumps(asdict(fixture.routes), sort_keys=True, separators=(",", ":"),
                                        default=str).encode()).hexdigest()
        m, o = fixture_owner(root, pin)
        self.assertIs(o, m.prior.live.acm.observer())
        original = m.prior.notice.Port.bind
        self.enterContext(patch.object(m.prior.notice.Port, "bind", side_effect=lambda key: original(key, fixture.usb)))
        self.enterContext(patch.object(m.prior, "calibrated_identity", return_value={"topology_sha256":topology}))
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
        binding = dict(endpoint=dict(topology_sha256=topology), run_dir=str(run), version=m.PROFILE, target=m.owner.TARGET)
        key = o.sha(o.canonical(binding))
        prepared = dict(binding=binding,binding_sha256=key)
        outer = dict(profile=m.PROFILE, run=str(run), candidate=m.CANDIDATE, original=m.prior.live.parent.ORIGINAL,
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
        _, valid, claim, _ = m.setup(run,approval)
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
        original_checked = m.checked_connector
        def select_during_port_check(top):
            pair = original_checked(top)
            save(ticket/"replug-selected.json", intent)
            return pair
        with patch.object(m, "checked_connector", side_effect=select_during_port_check):
            self.assertFalse(valid())
        (ticket/"replug-selected.json").unlink()
        self.assertTrue(claim())
        with self.assertRaises(FileExistsError):
            claim()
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
            args[-1:] = ["import sys; sys.path.insert(0,sys.argv[1]); from test_s20plus_g986n_tlmm_connector_f1 import child,Path; child(Path(sys.argv[2]),sys.argv[3])",str(ROOT/"tests"),str(root),pin]
            with subprocess.Popen(args,stdin=sock,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                sock.close()
                o.open_for_child(host,run,approval)
                end=time.monotonic()+3
                while termios.tcgetattr(slave)[3] & termios.ICANON:
                    self.assertLess(time.monotonic(),end)
                    time.sleep(.005)
                payload = (EXP/"usb-acm-only/received.bin").read_bytes()
                self.assertEqual((len(payload),payload[:83]),(126,banner))
                os.write(master,banner)
                time.sleep(.05)
                os.write(master,payload[83:-1])
                time.sleep(.05)
                os.write(master,b"\n")
                stdout,stderr=proc.communicate(timeout=8)
                self.assertEqual(proc.returncode,0,stderr)
        raw,result=json.loads(stdout)
        self.assertEqual(bytes.fromhex(raw["stream_hex"]),payload)
        self.assertEqual(result,o.derive(raw,intent))
        self.assertEqual(result["state"],"pid1_exact")
        self.assertEqual(raw["endpoint_before"],raw["endpoint_after"])
        self.assertTrue(all(result["live_status"][k] is True for k in ("gpio24_return","wait_completed","outer_return")))
        detach(fixture.slow)
        fixture.attach(fixture.fast,download=True)
        self.assertIsNone(o.lookup(topology,serial))
        self.assertFalse(valid())


if __name__ == "__main__":
    unittest.main()

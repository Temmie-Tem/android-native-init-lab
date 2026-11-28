"""Type-C root-port mapping and the actual S20+ ACM open/sample/derive path."""
from contextlib import ExitStack
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"workspace/public/src/scripts/revalidation"))
import s20plus_g986n_connector_acm as route

EXP = ROOT/"workspace/private/analysis/s20plus-y2q-tlmm-replug-h0-20261129"


class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.usb = self.root/"usb"
        self.typec = self.root/"typec"
        self.tty = self.root/"tty"
        self.connector = self.typec/"port0"
        self.connector.mkdir(parents=True)
        self.usb.mkdir()
        self.tty.mkdir()
        self.fast = self.add_port(5, 3, "3.10", self.connector)
        self.slow = self.add_port(8, 1, "2.00", self.connector)
        self.topology = route.port_digest("5-3")
        self.routes = route.Connector.bind(self.topology, self.usb, self.typec)
        self.serial = "y2q-"+"ab"*16

    def add_port(self, bus, port, version, connector):
        hub = self.root/f"controller-{bus}"/f"usb{bus}"
        p = hub/f"{bus}-0:1.0"/f"usb{bus}-port{port}"
        p.mkdir(parents=True)
        (hub/"version").write_text(version)
        (self.usb/hub.name).symlink_to(hub)
        (p/"connector").symlink_to(connector)
        (connector/p.name).symlink_to(p)
        (p/"state").write_text("not attached\n")
        return p

    def attach(self, port, *, download=False, tty="ttyACM1", dev="166:1"):
        bus, number = route.PORT.fullmatch(port.name).groups()
        name = f"{bus}-{number}"
        node = port.parent.parent/name
        node.mkdir()
        (port/"state").write_text("configured\n")
        (port/"device").symlink_to(node)
        (node/"port").symlink_to(port)
        (self.usb/name).symlink_to(node)
        attrs = dict(idVendor="1d6b", idProduct="0104", serial=self.serial,
                     product="S20+ y2q mainline witness", busnum=bus, devnum="23", speed="480")
        if download:
            attrs.update(idVendor="04e8", idProduct="685d", product="SM8250", serial="", speed="5000")
        for key, value in attrs.items():
            (node/key).write_text(value+"\n")
        if not download:
            interface = node/(name+":1.0")
            interface.mkdir()
            for key,value in dict(bInterfaceNumber="00", bInterfaceClass="02",
                                  bInterfaceSubClass="02", bInterfaceProtocol="00").items():
                (interface/key).write_text(value)
            driver = self.root/"cdc_acm"
            driver.mkdir(exist_ok=True)
            (interface/"driver").symlink_to(driver)
            entry = self.tty/tty
            entry.mkdir()
            (entry/"device").symlink_to(interface)
            (entry/"dev").write_text(dev)
        return node

    def lookup(self):
        from s20plus_g986n_cstage_acm import lookup
        return self.routes.lookup(self.topology, self.serial, usb=self.usb, typec=self.typec, tty=self.tty,
                                  lookup_acm=lookup)

    @unittest.skipUnless((EXP/"packaged/pair.json").is_file(), "requires retained ACM observer")
    def test_download_and_wrong_connector(self):
        other = self.typec/"port1"
        other.mkdir()
        self.attach(self.add_port(9, 1, "2.00", other), tty="ttyACM2")
        self.assertIsNone(self.lookup())
        self.attach(self.fast, download=True)
        self.assertIsNone(self.lookup())
        # Even a matching ACM on the bound USB2 side cannot win during Download.
        self.attach(self.slow)
        self.assertIsNone(self.lookup())

    @unittest.skipUnless((EXP/"packaged/pair.json").is_file(), "requires retained ACM observer")
    def test_reciprocal_mapping_and_generation(self):
        from s20plus_g986n_cstage_acm import lookup
        node = self.attach(self.slow)
        self.assertIsNone(lookup(self.topology, self.serial, self.usb, self.tty))
        (node/"port").unlink()
        self.assertIsNone(self.lookup())
        (node/"port").symlink_to(self.slow)
        first = self.lookup()
        self.assertEqual(first[0].tty_name, "ttyACM1")
        (node/"devnum").write_text("24")
        self.assertNotEqual(first[1], self.lookup()[1])
        (node/"serial").write_text("old")
        self.assertIsNone(self.lookup())
        (self.slow/"connector").unlink()
        (self.slow/"connector").symlink_to(self.typec)
        with self.assertRaises(ValueError):
            self.lookup()

    def test_incomplete_or_ambiguous_mapping(self):
        link = self.connector/self.slow.name
        link.unlink()
        with self.assertRaises(ValueError):
            route.Connector.bind(self.topology, self.usb, self.typec)
        link.symlink_to(self.slow)
        self.add_port(9, 2, "2.00", self.connector)
        with self.assertRaises(ValueError):
            route.Connector.bind(self.topology, self.usb, self.typec)

    @unittest.skipUnless((EXP/"usb-idle-acm/received.bin").is_file(), "requires retained y2q guest captures")
    def test_guest_bytes_on_actual_open_and_sample(self):
        import s20plus_g986n_tlmm_replug_f1 as previous
        previous.bind()
        observer = previous.observer()
        for mode,expected,change in (("usb-acm-only", True, False), ("usb-idle-acm", False, False),
                                     ("usb-both", True, True)):
            with self.subTest(mode=mode), ExitStack() as stack:
                self.exercise_receiver(observer, (EXP/mode/"received.bin").read_bytes(), expected, change, stack)

    def exercise_receiver(self, observer, payload, expected, change, stack):
        serial, banner = observer.witness()
        self.serial = serial
        self.assertEqual((len(payload), payload[:83]), (126, banner))
        original_lookup = observer.lookup
        route.bind_receiver(observer, self.topology, usb=self.usb, typec=self.typec, tty=self.tty)
        stack.callback(setattr, observer, "lookup", original_lookup)
        master, slave = os.openpty()
        for fd in (master, slave):
            stack.callback(os.close, fd)
        pts = Path(os.ttyname(slave))
        dev = pts.stat().st_rdev
        devno = f"{os.major(dev)}:{os.minor(dev)}"
        if not (self.slow/"device").is_symlink():
            self.attach(self.slow, dev=devno)
        else:
            (self.tty/"ttyACM1"/"dev").write_text(devno)

        # Only the fixture tty name is translated to the actual PTY character node.
        class Devpts:
            def __truediv__(self, name):
                if name != "ttyACM1":
                    raise AssertionError(name)
                return pts

        def mock(obj, name, **kwargs):
            return stack.enter_context(patch.object(obj, name, **kwargs))
        mock(observer.tty_reader, "DEV_ROOT", new=Devpts())
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        run, ticket = temp/"run-1111111111111111111", temp/"ticket-1111111111111111111"
        run.mkdir()
        ticket.mkdir()
        def save(path, data):
            path.write_bytes(observer.canonical(data))
            path.chmod(0o400)
        now = datetime.now(timezone.utc)
        binding = dict(endpoint=dict(topology_sha256=self.topology), run_dir=str(run),
                       target=observer.base.OWNER.TARGET, version=observer.PROFILE)
        key = observer.sha(observer.canonical(binding))
        prepared = dict(binding=binding, binding_sha256=key)
        outer = dict(run=str(run), profile=observer.PROFILE, candidate=observer.CANDIDATE,
                     original=observer.base.ORIGINAL, issued=int(now.timestamp())-3,
                     expires=int(now.timestamp())+897, health=dict(topology_sha256=self.topology))
        grant = observer.sha(observer.canonical(outer))
        approval = observer.base.PREFIX+grant
        save(ticket/"prepared.json", outer)
        save(run/"prepared.json", prepared)
        save(ticket/"accepted.json", dict(grant_sha256=grant, approved_at=int(now.timestamp()),
                                        approval_sha256=observer.sha(approval.encode())))
        save(run/"candidate-result.json", dict(binding_sha256=key, classification="odin_transfer_completed",
             receipt=dict(ap=dict(sha256=observer.CANDIDATE)), replay_permitted=False, at=now.isoformat()))
        save(run/"candidate-observation-intent.json", dict(binding_sha256=key, timeout_seconds=180, at=now.isoformat()))
        guard = temp/"guard"
        save(guard, dict(run_dir=str(run), version=observer.PROFILE, candidate_sha256=observer.CANDIDATE, unresolved=True))
        mock(observer, "RUN_ROOT", new=temp)
        mock(observer.base, "RUN_ROOT", new=temp)
        mock(observer.base.OWNER, "GUARD", new=guard)
        mock(observer, "mark_selected", side_effect=lambda r,i: save(ticket/"selected.json",i))
        intent = observer.intent_for(run, prepared)
        save(ticket/"acm-intent.json", intent)

        host, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        stack.enter_context(host)
        stack.enter_context(child)
        host.settimeout(2)
        seen_banner = threading.Event()
        original = observer.finished
        def finished(data, marker):
            if data == banner:
                seen_banner.set()
            return original(data, marker)
        mock(observer, "finished", side_effect=finished)
        # get_descriptor() uses fd 0 in the real child; give it the socketpair.
        stdin = os.dup(0)
        os.dup2(child.fileno(), 0)
        stack.callback(os.close, stdin)
        stack.callback(os.dup2, stdin, 0)
        errors = []
        def open_and_send():
            try:
                observer.open_for_child(host, run, approval)
                import termios
                end = time.monotonic()+2
                while termios.tcgetattr(slave)[3] & termios.ICANON:
                    if time.monotonic() >= end:
                        raise TimeoutError("reader never entered raw mode")
                    time.sleep(.002)
                os.write(master, banner)
                if not seen_banner.wait(1):
                    raise TimeoutError("reader stopped before status")
                if change:
                    (self.usb/"8-1"/"devnum").write_text("24")
                os.write(master, payload[83:])
            except Exception as exc:
                errors.append(exc)
        thread = threading.Thread(target=open_and_send)
        thread.start()
        try:
            raw = observer.sample(run, prepared, intent, time.monotonic()+3)
        finally:
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(bytes.fromhex(raw["stream_hex"]), payload)
        result = observer.derive(raw, intent)
        if change:
            self.assertNotEqual(raw["endpoint_before"], raw["endpoint_after"])
            self.assertEqual(result["state"], "unproved")
            self.assertIsNone(result["live_status"])
            return
        self.assertEqual(raw["endpoint_before"], raw["endpoint_after"])
        self.assertEqual(result["state"], "pid1_exact")
        facts = result["live_status"]
        self.assertEqual((facts["gpio24_return"], facts["wait_completed"], facts["outer_return"]),
                         (expected, expected, expected))

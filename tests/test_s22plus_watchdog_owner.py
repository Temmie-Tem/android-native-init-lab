"""H0: S22+ watchdog qualification owner (W12/W3) and its M4 runner registration. No device, no network."""
from contextlib import ExitStack
import datetime
import hashlib
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path[:0] = [str(SRC), str(SRC / 'scripts/revalidation'), str(SRC / 'scripts/host_tools')]
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
from mainline.s22plus_root_handoff_h0 import apt_wire as wire, m4_collect
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from s22plus_native_records_v3 import clock, host_boot, pin, publish, read
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_session_v1 as session
import s22plus_mainline_task_v1 as task

ROUTE = (2).to_bytes(4, 'little') + bytes(828)


def certificate():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'w12 test')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=2)).sign(key, hashes.SHA256()))
    return key, cert


class FakeTLS:
    """The host end of a socketpair with the TLS session facts the owner checks."""
    def __init__(self, sock, cert):
        self.sock, self.der = sock, cert.public_bytes(ser.Encoding.DER)
        self.session_reused = False

    def version(self):
        return 'TLSv1.3'

    def getpeercert(self, binary_form=False):
        return self.der

    def __getattr__(self, name):
        return getattr(self.sock, name)


class FakeUDP:
    def __init__(self, folder):
        self.folder, self.sent = folder, []

    def sendto(self, data, addr):
        # Consume-before-send: the decision record already exists when a reply leaves.
        self.sent.append((data, addr, (self.folder/'switch-consumed.json').exists()))
        return len(data)


def exact(sock, n):
    data = b''
    while len(data) < n:
        part = sock.recv(n - len(data))
        if not part:
            raise EOFError
        data += part
    return data


def guest(sock, *, variant, boot, image_task, key, peer, steps):
    """Handset side of W12/W3 transport.go, reduced to the wire."""
    try:
        request = exact(sock, 40)
        assert request[:8] == b'W12REQ01'
        nonce = request[8:]
        hello = b'W12HEL01' + image_task + nonce + os.urandom(32) + boot.encode() + ROUTE
        signature = key.sign(b'S22-FYG8-USB-ROUTE-v1' + peer + nonce + boot.encode() + ROUTE, ec.ECDSA(hashes.SHA256()))
        hello += bytes([len(signature)]) + signature
        sock.sendall(hello)
        ctx = hashlib.sha256(hello).digest()
        answer = exact(sock, 40)
        if answer != b'W12ALLOW' + ctx:
            return answer[:8].decode()
        for i in range(steps):
            sock.sendall(b'W12STEP1' + ctx + bytes([i]))
            if exact(sock, 41)[:8] != b'W12CONT1':
                return 'stopped'
        if variant == 'W12':
            sock.sendall(b'W12DONE1' + ctx)
            return 'done'
        sock.sendall(b'W3STALL1' + ctx)
        return 'stall' if exact(sock, 40) == b'W3STACK1' + ctx else 'no-ack'
    except (EOFError, OSError):
        return 'closed'


class OwnerFixture(unittest.TestCase):
    variant = 'W12'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / owner.FOLDER
        self.folder.mkdir(mode=0o700)
        self.ec, self.cert = certificate()
        self.peer = self.cert.fingerprint(hashes.SHA256())
        self.wifi_key, self.image_task = os.urandom(32), os.urandom(32)
        files = self.root / 'files'
        files.mkdir()
        for name, data in (('wifi.key', self.wifi_key), ('binding', self.image_task),
                           ('server.crt', self.cert.public_bytes(ser.Encoding.PEM)), ('initramfs', b'i'), ('kernel', b'k')):
            (files / name).write_bytes(data)
        self.value = dict(schema='s22plus-mainline-watchdog-delivery-v1', variant=self.variant, steps=owner.STEPS[self.variant],
                          port=owner.PORT, control_port=owner.WIFI_PORT, wifi_key=pin(files / 'wifi.key'),
                          binding=pin(files / 'binding'), credentials={'server.crt': pin(files / 'server.crt')},
                          runtime_sources=dict(initramfs=pin(files / 'initramfs'), kernel=pin(files / 'kernel')),
                          lan_plan=dict(host='192.168.0.8/24', interface='lan0', ifindex=4))
        now = clock()
        self.grant = publish(files / 'grant.json', dict(host_boot=host_boot(), deadline_ns=now + 2100 * 10**9))
        self.request = dict(task=publish(files / 'task.json', dict(N={})), grant=self.grant)
        bound = dict(operation=self.request['task'], from_ns=now - 10**9, end_ns=now + 900 * 10**9)
        self.meta = owner.open_owner(self.folder, request=self.request, value=self.value, cert=self.cert,
                                     grant=read(files / 'grant.json'), bound=bound)
        self.patches = ExitStack()
        self.patches.enter_context(mock.patch('mainline.s22plus_native_data_backup_h0.receive_tls.admit_route'))
        self.patches.enter_context(mock.patch.object(owner, '_route_writes', return_value=1))

    def tearDown(self):
        self.patches.close()
        self.tmp.cleanup()

    def switch(self, boot, *, station='192.168.0.23', ms=40000, purpose=owner.PURPOSE, key=None, udp=None):
        packet = wire.packet(key or self.wifi_key, wire.PROGRESS, boot.bytes, os.urandom(32), self.image_task,
                             wire.PROGRESS_BODY.pack(1, ms, purpose))
        udp = udp or FakeUDP(self.folder)
        return owner.switch_request(self.folder, self.meta, self.wifi_key, packet, station, 40000, udp), udp, packet

    def session(self, boot, **events):
        host, device = socket.socketpair()
        result = {}
        worker = threading.Thread(target=lambda: result.setdefault('guest', guest(
            device, variant=self.variant, boot=str(boot), image_task=self.image_task, key=self.ec, peer=self.peer,
            steps=owner.STEPS[self.variant])))
        worker.start()
        try:
            outcome = owner.tls_exchange(FakeTLS(host, self.cert), self.folder, self.meta, self.cert,
                                         on_event=lambda kind, value: events.get(kind, lambda v: None)(value))
        finally:
            host.close()
            worker.join(10)
            device.close()
        return outcome, result.get('guest')

    def proof(self):
        return owner.proof(None, self.request, self.value, self.root)


class SwitchPermissionTest(OwnerFixture):
    def test_first_boot_consumes_before_reply_and_every_later_boot_is_refused(self):
        import uuid
        first, second = uuid.uuid4(), uuid.uuid4()
        disposition, udp, packet = self.switch(first)
        self.assertEqual(disposition, 'grant')
        data, addr, consumed_before = udp.sent[0]
        self.assertTrue(consumed_before)
        self.assertEqual(data, wire.reply(self.wifi_key, packet, b'R'))
        self.assertEqual(read(self.folder / 'switch-consumed.json')['boot'], str(first))
        for boot in (second, first):  # a new boot ID and a replayed first boot (lost reply) both stay closed
            disposition, udp, packet = self.switch(boot)
            self.assertEqual(disposition, 'deny')
            self.assertEqual(udp.sent[0][0], wire.reply(self.wifi_key, packet, b'D'))
        self.assertEqual(len(list(self.folder.glob('switch-*-denied.json'))), 2)

    def test_unauthenticated_or_foreign_requests_get_no_reply(self):
        import uuid
        for kwargs in (dict(key=os.urandom(32)), dict(purpose=bytes(32)), dict(station='10.0.0.5'),
                       dict(station='192.168.0.8')):
            with self.subTest(**{k: str(v)[:12] for k, v in kwargs.items()}):
                disposition, udp, _ = self.switch(uuid.uuid4(), **kwargs)
                self.assertIsNone(disposition)
                self.assertEqual(udp.sent, [])
        self.assertFalse((self.folder / 'switch-consumed.json').exists())

    def test_stop_expired_window_host_restart_or_late_guest_refuse(self):
        import uuid
        cases = (('stop', lambda: owner.stop(self.folder, 'operator'), {}),
                 ('late-guest', lambda: None, dict(ms=110000)),
                 ('host-restart', lambda: None, {}),
                 ('expired', lambda: None, {}))
        for name, before, kwargs in cases:
            with self.subTest(name), ExitStack() as stack:
                for p in self.folder.glob('switch-*'):
                    p.unlink()
                if (self.folder / 'stop.json').exists():
                    (self.folder / 'stop.json').unlink()
                before()
                if name == 'host-restart':
                    stack.enter_context(mock.patch.object(owner, 'host_boot', return_value='other-boot'))
                if name == 'expired':
                    stack.enter_context(mock.patch.object(owner, 'clock', return_value=self.meta['last_permit_ns']))
                disposition, _, _ = self.switch(uuid.uuid4(), **kwargs)
                self.assertEqual(disposition, 'deny')
                self.assertFalse((self.folder / 'switch-consumed.json').exists())

    def test_restarted_collector_cannot_reopen_the_owner(self):
        with self.assertRaises(FileExistsError):
            owner.open_owner(self.folder, request=self.request, value=self.value, cert=self.cert,
                             grant=read(Path(self.grant['path'])), bound=dict(operation=None, from_ns=0, end_ns=1))


class W12ExchangeTest(OwnerFixture):
    def test_permit_progress_and_disarm_rederive(self):
        import uuid
        boot = uuid.uuid4()
        self.assertEqual(self.switch(boot)[0], 'grant')
        seen = []
        outcome, guest_result = self.session(boot, **{'after-consume': lambda b: seen.append(
            (self.folder / 'consumed.json').exists())})
        self.assertEqual((outcome, guest_result), ('completed', 'done'))
        self.assertEqual(seen, [True])
        facts = self.proof()
        self.assertEqual(facts['status'], m4.WATCHDOG_W12.status)
        self.assertEqual(facts['permitted_boot'], str(boot))
        self.assertEqual(len(facts['progress_acknowledgements']), 14)
        self.assertEqual((facts['switch_grants'], facts['experiment_permits']), (1, 1))

    def test_usb_boot_must_be_the_switch_permitted_boot(self):
        import uuid
        self.assertEqual(self.switch(uuid.uuid4())[0], 'grant')
        with self.assertRaisesRegex(ValueError, 'foreign USB boot'):
            self.session(uuid.uuid4())
        self.assertTrue((self.folder / 'stop.json').exists())
        self.assertFalse((self.folder / 'consumed.json').exists())

    def test_lost_permit_reply_never_permits_again(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        outcome, guest_result = self.session(boot, **{'after-consume': lambda b: 'drop'})
        self.assertEqual(outcome, 'lost')
        self.assertEqual(guest_result, 'closed')
        # The same boot reconnecting and a new boot both stay closed.
        outcome, guest_result = self.session(boot)
        self.assertEqual((outcome, guest_result), ('denied', 'W12DENY1'))
        self.assertEqual(self.switch(uuid.uuid4())[0], 'deny')
        with self.assertRaises((ValueError, OSError, KeyError)):
            self.proof()

    def test_stop_during_progress_is_no_proof(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        outcome, guest_result = self.session(boot, step=lambda i: i == 3 and owner.stop(self.folder, 'operator'))
        self.assertEqual((outcome, guest_result), ('stopped', 'stopped'))
        self.assertEqual(read(self.folder / 'step-03.json')['decision'], 'STOP')
        with self.assertRaises((ValueError, OSError, KeyError)):
            self.proof()


class W3ExchangeTest(OwnerFixture):
    variant = 'W3'

    def test_marker_before_ack_and_reentry_refusal(self):
        import uuid
        boot, reentry = uuid.uuid4(), uuid.uuid4()
        self.switch(boot)
        outcome, guest_result = self.session(boot)
        self.assertEqual((outcome, guest_result), ('stalled', 'stall'))
        marker = read(self.folder / 'stall-marker.json')
        self.assertEqual(marker['boot'], str(boot))
        self.assertEqual(self.switch(reentry)[0], 'deny')
        facts = self.proof()
        self.assertEqual(facts['status'], m4.WATCHDOG_W3.status)
        self.assertTrue(facts['reentry_refused'])
        self.assertEqual(facts['reentry_boots'], [str(reentry)])
        self.assertEqual(len(facts['progress_acknowledgements']), 3)

    def test_stop_before_marker_withholds_the_stall(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        outcome, guest_result = self.session(boot, **{'before-marker': lambda b: owner.stop(self.folder, 'operator')})
        self.assertEqual(outcome, 'stopped-before-stall')
        self.assertIn(guest_result, ('closed', 'no-ack'))
        self.assertFalse((self.folder / 'stall-marker.json').exists())
        with self.assertRaises((ValueError, OSError, KeyError)):
            self.proof()

    def test_proof_rejects_a_marker_of_another_boot(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        self.session(boot)
        path = self.folder / 'stall-marker.json'
        value = read(path)
        path.chmod(0o600)
        path.unlink()
        publish(path, dict(value, boot=str(uuid.uuid4())))
        with self.assertRaisesRegex(ValueError, 'fault-entry marker'):
            self.proof()

    def test_reentry_absent_is_reported_not_invented(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        self.session(boot)
        facts = self.proof()
        self.assertFalse(facts['reentry_refused'])
        self.assertEqual(facts['reentry_boots'], [])


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        self.root = SRC.parents[2]

    def test_watchdog_releases_are_m4_without_service_observers(self):
        for version, variant in ((m4.WATCHDOG_W12, 'W12'), (m4.WATCHDOG_W3, 'W3')):
            image = dict(schema=version.schema, profile=task.profile.PROFILE, runtime_sources={})
            with self.subTest(variant):
                self.assertIs(m4.release(image), version)
                self.assertTrue(task.profile.m4_image(image))
                self.assertTrue(task.profile.timed_return(image))
                self.assertNotIn(version, (*m4.HTTP_RELEASES, *m4.LAN_RELEASES))
                self.assertNotIn(version, m4.PC_MINUTES)
                self.assertEqual(version.status, owner.STATUS[variant])
                self.assertEqual(m4.WATCHDOG_MINUTES[version], 10)
                self.assertEqual(task.task_seconds(image, task.profile), 2100)
                self.assertIn(str(Path(version.review).relative_to('workspace/public/src')), backend.BACKEND_RUNTIME_IMPORTS)
        self.assertEqual(m4.WATCHDOG_W12.previous_owner, m4.PC_PANEL_OFF_DRAIN.owner)
        self.assertEqual(m4.WATCHDOG_W12.previous, 'b12000d756cbdf4c9f83d3adf3ad04c906d9a6dd160b84aaa902877f8d20c609')
        self.assertEqual(m4.WATCHDOG_W3.previous_owner, m4.WATCHDOG_W12.owner)
        self.assertIsNone(m4.WATCHDOG_W3.previous)

    def test_ten_minute_guardian_needs_the_2100_second_grant(self):
        now = 10**12
        m4_collect.check_budget(now + 2100 * 10**9, 'departure', now + 30 * 10**9, service_minutes=10)
        with self.assertRaisesRegex(Exception, 'insufficient M4 recovery reserve'):
            m4_collect.check_budget(now + 1800 * 10**9, 'departure', now + 30 * 10**9, service_minutes=10)

    def test_source_paths_add_owner_module_and_variant_handset(self):
        base = SRC / 'mainline/s22plus_wdt_h0'
        w12 = task.source_paths(self.root, image=dict(schema=m4.WATCHDOG_W12.schema, profile=task.profile.PROFILE, runtime_sources={}))
        w3 = task.source_paths(self.root, image=dict(schema=m4.WATCHDOG_W3.schema, profile=task.profile.PROFILE, runtime_sources={}))
        for name in ('watchdog_owner.py', 'g0q_gunyah_wdt_reg.c', 'handset/board.inc'):
            self.assertIn(base / name, w12)
            self.assertIn(base / name, w3)
        self.assertIn(base / 'handset/w12_init.c', w12)
        self.assertNotIn(base / 'g0q_wdt_stall.c', w12)
        self.assertEqual(set(w3) - set(w12), {base / 'g0q_wdt_stall.c', base / 'handset/w3_init.c', base / 'handset/w3_transport.go'})
        for path in (*w12, *w3):
            if 's22plus_wdt_h0' in str(path):
                self.assertTrue(path.is_file(), path)

    def test_open_grant_refuses_w3_until_w12_closed(self):
        image = dict(schema=m4.WATCHDOG_W3.schema, profile=task.profile.PROFILE, runtime_sources={})
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(task, 'private_path', side_effect=lambda root, p: Path(p)))
            stack.enter_context(mock.patch.object(task, 'pin', return_value={}))
            stack.enter_context(mock.patch.object(task, 'read', return_value=dict(N=image)))
            stack.enter_context(mock.patch.object(task, 'validate_task'))
            stack.enter_context(mock.patch.object(task.tasks, 'approval_text', return_value='a'))
            with self.assertRaisesRegex(Exception, 'W3 waits for the closed W12 run'):
                task.open_grant(self.root, self.root / 'x/task-1/task.json', returned_approval='a', operator_statement='a')

    def test_terminal_reports_watchdog_facts_without_a_service_file(self):
        image = dict(schema=m4.WATCHDOG_W3.schema, profile=task.profile.PROFILE, runtime_sources={})
        proof = dict(status=m4.WATCHDOG_W3.status, variant='W3', permitted_boot='b', experiment_permits=1, reentry_refused=True)
        with mock.patch.object(session.access, 'rederive', return_value={'proof': proof}), \
                mock.patch.object(session, 'link_fact', side_effect=lambda adapter, request, result: result):
            result = session.terminal(None, {'N': image}, recovered=True)
        self.assertEqual(result['status'], m4.WATCHDOG_W3.status)
        self.assertTrue(result['watchdog_reentry_refused'])
        self.assertNotIn('service_file_state', result)
        with mock.patch.object(session.access, 'rederive', side_effect=ValueError('missing marker')), \
                mock.patch.object(session, 'link_fact', side_effect=lambda adapter, request, result: result):
            result = session.terminal(None, {'N': image}, recovered=True)
        self.assertEqual(result['status'], 'NO_PROOF')

    def test_cleanup_covers_the_watchdog_network_phase(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'network-W').mkdir()
            with mock.patch.object(m4_collect.access, 'cleanup', return_value=dict(status='REMOVED')) as cleanup:
                result = m4_collect.cleanup_network(mock.Mock(configuration=None), {}, Path(tmp))
            self.assertEqual(result, {'W': dict(status='REMOVED')})
            cleanup.assert_called_once()


if __name__ == '__main__':
    unittest.main()

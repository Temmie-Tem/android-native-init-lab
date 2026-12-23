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
from s22plus_native_records_v3 import SessionError, clock, host_boot, pin, publish, read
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
        if variant == 'W3':
            sample = W12Observations()
            sample.setUp()
            def evidence(lo, hi):
                for row in sample.rows[lo:hi]:
                    sock.sendall(b'W12DIAG1'+ctx+bytes.fromhex(row['raw'])[40:])
        for i in range(steps):
            if variant == 'W3' and i:
                evidence(0 if i == 1 else 12, 10+2*i)
            sock.sendall(b'W12STEP1' + ctx + bytes([i]))
            if exact(sock, 41)[:8] != b'W12CONT1':
                return 'stopped'
        if variant == 'W12':
            sock.sendall(b'W12DONE1' + ctx)
            return 'done'
        evidence(14, 16)
        sock.sendall(b'W3STALL1' + ctx)
        if exact(sock, 40) != b'W3STACK1' + ctx:
            return 'no-ack'
        evidence(15, 16)
        for k, t in ((17, 40020), (18, 42030)):
            sock.sendall(b'W12DIAG1'+ctx+owner._W12_RECORD.pack(254, k, 7, 1, 0, t, t, b''))
        sock.sendall(b'W3ENTRY1'+ctx)
        return 'stall'
    except (EOFError, OSError):
        return 'closed'


class W12Observations(unittest.TestCase):
    def setUp(self):
        self.ctx, self.rows = os.urandom(32), []
        self.elapsed = 30000

        def add(k, i=0, body=b''):
            packet = b'W12DIAG1' + self.ctx + owner._W12_RECORD.pack(
                254, k, i, 1, 0, self.elapsed, self.elapsed, body)
            self.rows.append(dict(raw=packet.hex(), before=i+1 if k <= 12 else 14))

        add(1)
        add(2)
        add(3, body=b'WREG2 REGISTERED uids=ff states=ff uid=19bd54bd,b37571b,946f609b,54539de6 pre=0,0,0,0')
        for kind in range(4, 10):
            add(kind, body=b'0 0 0 0' if kind in (4, 7) else b'')
        add(10, body=b'32')
        for i in range(14):
            if i:
                self.elapsed += 5000
            add(11, i)
            add(12, i, b'0 2147483649 0 0')
        add(13)
        add(14)
        add(15, body=b'0 0 0 0')
        self.elapsed += 33000
        add(16, body=b'0 0 33000 0')

    def change(self, index, field, value):
        rows = self.rows.copy()
        data = bytes.fromhex(rows[index]['raw'])
        fields = list(owner._W12_RECORD.unpack(data[40:]))
        fields[field] = value
        rows[index] = dict(rows[index], raw=(data[:40]+owner._W12_RECORD.pack(*fields)).hex())
        return rows

    def test_registration_requires_both_complete_masks_and_fyg8(self):
        tail = b'uid=19bd54bd,b37571b,946f609b,54539de6 pre=0,0,0,0'
        head = b'WREG2 REGISTERED uids=ff states=ff '
        for bad in (b'WREG1 REGISTERED '+tail, head.replace(b'uids=ff', b'uids=7f')+tail,
                    head.replace(b'states=ff', b'states=fe')+tail, head+tail.replace(b'19bd', b'19be'),
                    head+tail.replace(b'pre=0,0', b'pre=0,2'), head+tail.replace(b'pre=0', b'pre=36'),
                    head+tail[:-1]+b'18446744073709551616'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                owner._w12_check(self.change(2, -1, bad)[:12], self.ctx, 1)

    def test_paired_timers_and_status_boundaries(self):
        owner._w12_check(self.rows, self.ctx, 14)
        for body in (b'0 1 20 0', b'0 2147483649 999 17'):
            owner._w12_check(self.change(11, -1, body), self.ctx, 14)
        for bad in (b'0 2147483649 1000 0', b'36 1 0 0', b'0 2147483648 0 0',
                    b'0 2147483651 0 0', b'0 0 0 0', b'0 1 0 0 trailing'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                owner._w12_check(self.change(11, -1, bad), self.ctx, 14)
        for row, field, bad in ((2, -1, b'WREG1 SKIP_IMAGE'), (3, -1, b'0 1 0 0'),
                                (9, -1, b'31'), (10, 3, 0), (11, 6, 31000), (12, 5, 34999),
                                (15, 2, 0), (40, -1, b'0 2147483648 0 0'), (41, 5, 127999)):
            with self.subTest(row=row), self.assertRaises(ValueError):
                owner._w12_check(self.change(row, field, bad), self.ctx, 14)
        delayed = self.rows.copy()
        for j in range(12, len(delayed)):
            raw = bytes.fromhex(delayed[j]['raw'])
            f = list(owner._W12_RECORD.unpack(raw[40:]))
            f[5] += 10000
            f[6] += 10000
            delayed[j] = dict(delayed[j], raw=(raw[:40] + owner._W12_RECORD.pack(*f)).hex())
        with self.assertRaises(ValueError):
            owner._w12_check(delayed, self.ctx, 14)

    def test_missing_duplicate_wrong_step_or_context_fails(self):
        owner._w12_check(self.rows[:12], self.ctx, 1)
        for rows, ctx in ((self.rows[:-1], self.ctx), (self.rows*2, self.ctx),
                          (self.rows, os.urandom(32)), ([dict(self.rows[0], before=0)]+self.rows[1:], self.ctx)):
            with self.assertRaises(ValueError):
                owner._w12_check(rows, ctx, 14)


class ConduitProof(unittest.TestCase):
    def setUp(self):
        self.ctx = os.urandom(32)

    def rows(self, sample):
        def frame(k):
            payload = sample if k == 3 else b''
            raw = owner._W12_RECORD.pack(254, k, 0, 1, 0, k, k, payload)
            return dict(raw=(b'W12DIAG1'+self.ctx+raw).hex(), at=k+1)
        return [frame(i) for i in (1, 2, 3)]

    def test_conduit_observation_never_reports_ping_or_disarm(self):
        self.assertEqual(owner.STEPS['CONDUIT'], 1)
        self.assertNotEqual(owner.STATUS['CONDUIT'], owner.STATUS['W12'])
        for version, conduit, method in [(65536, 0, 'smc'), (65536, 0, 'hvc'), (65537, 1, 'smc'),
                                         (65538, 2, 'hvc'), (65537, 0, 'disabled')]:
            sample = f'WPATH1 smccc={version:08x} conduit={conduit} dt={method}'.encode()
            self.assertEqual(owner._conduit_check(self.rows(sample), self.ctx),
                             dict(smccc_version=version, conduit=conduit, psci_method=method))

    def test_reject_foreign_or_inconsistent_snapshot(self):
        rows = self.rows(b'WPATH1 smccc=00010000 conduit=0 dt=smc')
        for invalid in (rows[:-1], rows[::-1], rows+rows, self.rows(b'WREG1 SKIP_CONDUIT'),
                        self.rows(b'WPATH1 smccc=00010000 conduit=1 dt=smc'),
                        self.rows(b'WPATH1 smccc=00010001 conduit=3 dt=smc'),
                        self.rows(b'WPATH1 smccc=00010001 conduit=1 dt=smc\x00x')):
            with self.assertRaises(ValueError):
                owner._conduit_check(invalid, self.ctx)
        with self.assertRaises(ValueError):
            owner._conduit_check(rows, os.urandom(32))

    def test_path_terminal_required_on_replay(self):
        rows = self.rows(b'WPATH1 smccc=00010000 conduit=0 dt=smc')
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            publish(folder/'step-00.json', dict(at=1))
            for i, row in enumerate(rows):
                publish(folder/f'diag-{i:02d}.json', row)
            path = folder/'path.json'
            args = folder, dict(context=self.ctx.hex()), dict(at=1), dict(end_ns=6)
            for tag in (b'W12DONE1', b'W3STALL1', b'W12PATH1'):
                path.unlink(missing_ok=True)
                publish(path, dict(terminal=(tag+self.ctx).hex(), at=5, sample=owner._conduit_check(rows, self.ctx)))
                if tag == b'W12PATH1':
                    self.assertEqual(owner._conduit_proof(*args)['conduit_snapshot']['conduit'], 0)
                else:
                    with self.assertRaises(ValueError):
                        owner._conduit_proof(*args)
            publish(folder/'done.json', dict(at=5))
            with self.assertRaises(ValueError):
                owner._conduit_proof(*args)


class GuestSnapshot(unittest.TestCase):
    ctx = bytes(range(32))

    def rows(self, *, omit=(), bad_uid=-1, flags=0, rc=0, label=7, end=12, mask='ff', pad=b''):
        def row(k, step, payload, t):
            raw = owner._W12_RECORD.pack(254, k, step, 1, 0, t, t, payload)
            return dict(raw=(b'W12DIAG1'+self.ctx+raw).hex(), at=t+1)
        rows = [row(1, 0, b'', 1), row(2, 0, b'', 2),
                row(3, 0, f'WSNAP1 CLEAN uid=ff status={mask}'.encode(), 3)]
        for i in range(8):
            if i in omit:
                continue
            first = 0x19bd54bd if i != bad_uid else 0x119bd54bd
            body = (f'cpu={label if i == 7 else i} uid={first:016x},000000000b37571b,00000000946f609b,0000000054539de6 '
                    f'status={rc:016x},{flags:016x},{i:016x},0000000000000000')
            rows.append(row(17, i, body.encode()+pad, i+4 if i != 7 else end))
        return rows

    def test_complete_disabled_set_only(self):
        self.assertEqual(owner.STEPS['SNAPSHOT'], 1)
        self.assertEqual(owner.STATUS['SNAPSHOT'], 'AUTHENTICATED_W12_DISABLED_SNAPSHOT')
        rows = self.rows()
        samples = owner._snapshot_check(rows, self.ctx)
        self.assertEqual([x['status'] for x in samples], [[0, 0, i, 0] for i in range(8)])
        for invalid in (self.rows(omit=(3,)), rows+rows, rows[:3]+rows[3:][::-1], self.rows(label=6),
                        self.rows(bad_uid=0), self.rows(bad_uid=7), self.rows(mask='7f'), self.rows(rc=36),
                        self.rows(flags=1), self.rows(flags=1 << 31), self.rows(flags=2), self.rows(flags=1 << 32),
                        self.rows(end=9), self.rows(end=780000), self.rows(pad=b'\0x')):
            with self.assertRaises(ValueError):
                owner._snapshot_check(invalid, self.ctx)
        with self.assertRaises(ValueError):
            owner._snapshot_check(rows, bytes(32))

    def test_snapshot_replay_requires_own_terminal_and_deadline(self):
        rows = self.rows()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            publish(folder/'step-00.json', dict(at=1))
            for i, row in enumerate(rows):
                publish(folder/f'diag-{i:02d}.json', row)
            path = folder/'snapshot.json'
            args = folder, dict(context=self.ctx.hex()), dict(at=1), dict(end_ns=15)
            for tag in (b'W12DONE1', b'W12PATH1', b'W3STALL1', b'W12SNAP1'):
                path.unlink(missing_ok=True)
                publish(path, dict(terminal=(tag+self.ctx).hex(), at=14, samples=owner._snapshot_check(rows, self.ctx)))
                if tag == b'W12SNAP1':
                    self.assertEqual(len(owner._snapshot_proof(*args)['guest_snapshot']), 8)
                else:
                    with self.assertRaises(ValueError):
                        owner._snapshot_proof(*args)
            with self.assertRaises(ValueError):
                owner._snapshot_proof(*args[:-1], dict(end_ns=14))
            publish(folder/'path.json', dict(at=14))
            with self.assertRaises(ValueError):
                owner._snapshot_proof(*args)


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
        if self.variant == 'W3':
            self.value['diagnostics'] = 'W3DIAG1'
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


class SwitchRejectionTest(OwnerFixture):
    """Packets the listener does not process get no reply and a bounded diagnostic record."""

    def raw(self, boot, *, verb=wire.PROGRESS, task=None, body=None, key=None, nonce=None):
        body = wire.PROGRESS_BODY.pack(1, 40000, owner.PURPOSE) if body is None else body
        return wire.packet(key or self.wifi_key, verb, boot.bytes, nonce or os.urandom(32),
                           self.image_task if task is None else task, body)

    def send(self, packet, *, station='192.168.0.23', port=40000):
        udp = FakeUDP(self.folder)
        return owner.switch_request(self.folder, self.meta, self.wifi_key, packet, station, port, udp), udp

    def rejected(self):
        return [read(p) for p in sorted(self.folder.glob('switch-rejected-*.json'))]

    def test_each_unprocessed_check_is_recorded_with_its_reason(self):
        import uuid
        boot = uuid.uuid4()
        good = self.raw(boot)
        self.assertEqual(self.send(good)[0], 'grant')
        cases = (('frame', os.urandom(40), {}),
                 ('frame', bytes(wire.LIMIT + 1), {}),
                 ('mac', self.raw(boot, key=os.urandom(32)), {}),
                 ('verb', self.raw(boot, verb=wire.HELLO, task=bytes(32), body=wire.HELLO_BODY.pack(1)), {}),
                 ('task', self.raw(boot, task=os.urandom(32)), {}),
                 ('station', self.raw(boot), dict(station='10.0.0.5')),
                 ('station', self.raw(boot), dict(station='192.168.0.8')),
                 ('port', self.raw(boot), dict(port=0)),
                 ('duplicate', good, {}),
                 ('stage', self.raw(boot, body=wire.PROGRESS_BODY.pack(2, 40000, owner.PURPOSE)), {}),
                 ('purpose', self.raw(boot, body=wire.PROGRESS_BODY.pack(1, 40000, bytes(32))), {}),
                 # An authenticated verb-5 frame of another length (a stage-8 terminal progress frame).
                 ('frame', wire.packet(self.wifi_key, wire.PROGRESS, boot.bytes, os.urandom(32), self.image_task,
                                       wire.PROGRESS_BODY.pack(8, 40000, owner.PURPOSE) + bytes(wire.FAILURE_DETAIL.size),
                                       stage8_terminal=True), {}))
        for reason, packet, where in cases:
            disposition, udp = self.send(packet, **where)
            self.assertIsNone(disposition, reason)
            self.assertEqual(udp.sent, [], reason)
        records = self.rejected()
        self.assertEqual([r['reason'] for r in records], [c[0] for c in cases])
        for record, (_, packet, where) in zip(records, cases):
            self.assertEqual((record['size'], record['station'], record['port']),
                             (len(packet), where.get('station', '192.168.0.23'), where.get('port', 40000)))
            if len(packet) <= wire.LIMIT:
                self.assertEqual(record['packet'], packet.hex())
            else:
                self.assertNotIn('packet', record)
        # No decision was recorded for any of them; the one grant is unchanged.
        self.assertEqual(len(list(self.folder.glob('switch-*-received.json'))), 1)
        self.assertEqual(list(self.folder.glob('switch-*-denied.json')), [])

    def test_records_stop_at_the_limit(self):
        import uuid
        for _ in range(owner.REJECT_LIMIT + 6):
            self.assertIsNone(self.send(self.raw(uuid.uuid4(), key=os.urandom(32)))[0])
        names = sorted(p.name for p in self.folder.glob('switch-rejected-*.json'))
        self.assertEqual(names, [f'switch-rejected-{i:02d}.json' for i in range(owner.REJECT_LIMIT)])

    def test_retry_after_a_lost_permit_reply_is_denied_and_recorded(self):
        """Handset retry: a fresh request of the same boot after the consumed 'R' was lost gets 'D'."""
        import uuid
        boot = uuid.uuid4()
        first = self.raw(boot)
        self.assertEqual(self.send(first)[0], 'grant')      # 'R' lost on the way
        retry = self.raw(boot)                               # fresh nonce, same boot
        disposition, udp = self.send(retry)
        self.assertEqual(disposition, 'deny')
        self.assertEqual(udp.sent[0][0], wire.reply(self.wifi_key, retry, b'D'))
        nonce = wire.request(self.wifi_key, retry)[2].hex()
        denied = read(self.folder / f'switch-{nonce}-denied.json')
        self.assertEqual(denied['boot'], str(boot))
        self.assertEqual(read(self.folder / 'switch-consumed.json')['nonce'], wire.request(self.wifi_key, first)[2].hex())
        # A resent identical datagram is a duplicate: no second decision, a rejection record only.
        self.assertEqual(self.send(retry)[0], None)
        self.assertEqual([r['reason'] for r in self.rejected()], ['duplicate'])
        self.assertEqual(len(list(self.folder.glob('switch-*-denied.json'))), 1)

    def test_proof_verifies_a_completed_run_with_rejections_and_listener_summary(self):
        """The live listener loop over a scripted socket: every datagram is counted and either
        answered or recorded, and proof() re-derives the records and the summary."""
        import queue
        import uuid

        class ScriptedUDP(FakeUDP):
            def __init__(self, folder):
                super().__init__(folder)
                self.inbox = queue.Queue()

            def settimeout(self, value):
                pass

            def recvfrom(self, size):
                try:
                    return self.inbox.get(timeout=0.05)
                except queue.Empty:
                    raise socket.timeout from None

        boot = uuid.uuid4()
        udp = ScriptedUDP(self.folder)
        listener = owner._Listener(self.folder, self.meta, self.wifi_key, udp)
        listener.thread.start()

        def deliver(*items):
            seen = listener.counts['packets'] + len(items)
            for packet, station in items:
                udp.inbox.put((packet, (station, 40000)))
            deadline = time.monotonic() + 10
            while listener.counts['answered'] + listener.counts['rejected'] < seen and time.monotonic() < deadline:
                time.sleep(0.02)
        good = self.raw(boot)
        deliver((self.raw(boot, key=os.urandom(32)), '192.168.0.23'), (good, '192.168.0.23'),
                (self.raw(boot), '10.0.0.5'), (good, '192.168.0.23'))
        self.assertEqual(self.session(boot)[0], 'completed')
        deliver((self.raw(boot, body=wire.PROGRESS_BODY.pack(2, 40000, owner.PURPOSE)), '192.168.0.23'))
        listener.finished.set()
        listener.thread.join(2)
        publish(self.folder / 'listener-summary.json', listener.summary())
        summary = read(self.folder / 'listener-summary.json')
        self.assertEqual((summary['packets'], summary['answered'], summary['rejected'], summary['errors'], summary['stopped']),
                         (5, 1, 4, 0, True))
        self.assertEqual([d[0] for d in udp.sent], [wire.reply(self.wifi_key, good, b'R')])
        facts = self.proof()
        self.assertEqual(facts['status'], 'AUTHENTICATED_W12_ARM_PING_DISARM')
        self.assertEqual(facts['switch_rejections'], 4)
        self.assertEqual([r['reason'] for r in self.rejected()], ['mac', 'station', 'duplicate', 'stage'])

    def test_proof_refuses_altered_or_unordered_rejections(self):
        import uuid
        boot = uuid.uuid4()
        self.assertEqual(self.send(self.raw(boot))[0], 'grant')
        self.assertEqual(self.session(boot)[0], 'completed')
        self.assertIsNone(self.send(self.raw(boot, key=os.urandom(32)))[0])
        self.assertEqual(self.proof()['switch_rejections'], 1)
        path = self.folder / 'switch-rejected-00.json'
        value = read(path)
        path.chmod(0o600)
        path.unlink()
        publish(path, dict(value, reason='stage'))
        with self.assertRaisesRegex(ValueError, 'rejection reason'):
            self.proof()
        path.chmod(0o600)
        path.unlink()
        publish(self.folder / 'switch-rejected-01.json', value)
        with self.assertRaisesRegex(ValueError, 'not contiguous'):
            self.proof()
        (self.folder / 'switch-rejected-01.json').chmod(0o600)
        (self.folder / 'switch-rejected-01.json').unlink()
        publish(path, value)
        publish(self.folder / 'listener-summary.json', dict(packets=2, answered=1, rejected=0, errors=1, stopped=True, at=clock()))
        with self.assertRaisesRegex(ValueError, 'listener summary'):
            self.proof()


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
        self.assertEqual(facts['status'], 'AUTHENTICATED_W12_ARM_PING_DISARM')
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

    def test_delayed_service_end_uses_pinned_request_timestamp(self):
        import uuid
        self.meta.update(variant='SESSION', lan_seconds=180, usb_observer='W3U1-32')
        self.assertEqual(self.switch(uuid.uuid4(), ms=104999)[0], 'grant')
        path = self.folder/'switch-consumed.json'
        record = read(path)
        received = read(Path(record['received']['path']))
        self.assertEqual(owner.service_end(self.folder), received['at'] - 104999 * 10**6 + owner.SERVICE_END)
        for wrong in (32000, 1, True, 104999.0):
            with mock.patch.object(owner, 'read', side_effect=lambda p: dict(record, guest_ms=wrong)
                                   if p == path else read(p)), self.assertRaisesRegex(ValueError, 'timestamp'):
                owner.service_end(self.folder)

    def test_usb_observation_is_bounded_authenticated_and_never_a_switch(self):
        import uuid
        boot = uuid.uuid4()
        fields = bytearray(16)
        stamp = clock()
        def frame(identity, stage=3, code=82, key=None):
            body = owner._USB_NOTE.pack(4, b'W3U1', stage, 10700, code, 0, 0, 0, *fields)
            return wire.packet(key or self.wifi_key, wire.PROGRESS, identity.bytes, os.urandom(32),
                               self.image_task, body, tree_terminal=True)
        def note(packet):
            return owner._usb_note(self.folder, self.meta, self.wifi_key, packet, '192.168.0.23', 40000)
        packet = frame(boot)
        self.assertTrue(note(packet))
        self.assertFalse((self.folder/'switch-consumed.json').exists())
        self.assertEqual(self.switch(boot)[0], 'grant')
        original = pin(self.folder/'switch-consumed.json')
        for invalid in (frame(uuid.uuid4()), frame(boot, key=os.urandom(32)), frame(boot, stage=12),
                        frame(boot, code=68), packet[:-1]+bytes([packet[-1]^1])):
            self.assertTrue(note(invalid))
        self.assertFalse(list(self.folder.glob('usb-note-*')))
        self.assertTrue(note(packet))
        self.assertTrue(note(frame(boot)))
        target = self.folder/'usb-note-accepted.json'
        row = read(target)
        self.assertEqual(row['packet'], packet.hex())
        self.assertEqual(owner.usb_observation(self.folder, self.meta, self.wifi_key, row)['event'], 'accepted')
        from s22plus_autonomous_cycle_v1 import SUSTAIN_INIT, SUSTAIN_MEMBERS, SUSTAIN_USB_INIT, SUSTAIN_DELAYED
        src = {k: dict(sha256=v) for k, v in SUSTAIN_MEMBERS.items()}
        for digest, duration in SUSTAIN_INIT.items():
            src['init'] = dict(sha256=digest)
            info = dict(runtime_sources=src, performance='current', idle_mode='deep',
                        variant='SESSION', lan_seconds=duration)
            tag = 'W3U1' if digest == SUSTAIN_USB_INIT else 'W3U1-32' if digest in SUSTAIN_DELAYED else None
            self.assertEqual(owner._usb_observer(info), tag)
            spec = dict(self.meta, variant='SESSION', lan_seconds=duration, usb_observer=tag)
            self.assertEqual(owner._observes_usb(spec), tag is not None)
            for ms in (0, 1, 31999, 32000, 104999, 105000, 109999, 110000):
                expected = 32000 <= ms < 105000 if digest in SUSTAIN_DELAYED else 0 < ms < 110000
                self.assertEqual(owner._switch_time(spec, ms), expected)
        probe = dict(self.meta, variant='SESSION', lan_seconds=180, usb_observer='W3U1')
        self.assertTrue(owner._usb_note(self.folder, probe, self.wifi_key, packet, row['station'], row['port']))
        self.assertEqual(owner.usb_observation(self.folder, probe, self.wifi_key, row)['event'], 'accepted')
        for foreign in [dict(probe, lan_seconds=610), dict(probe, usb_observer=None), dict(probe, variant='W12')]:
            self.assertFalse(owner._usb_note(self.folder, foreign, self.wifi_key, packet, row['station'], row['port']))
            with self.assertRaises(ValueError):
                owner.usb_observation(self.folder, foreign, self.wifi_key, row)
        for bad in [dict(row, at=stamp), dict(row, port=0), dict(row, station='192.0.2.1')]:
            with self.assertRaises(ValueError):
                owner.usb_observation(self.folder, self.meta, self.wifi_key, bad)
        self.assertEqual(len(list(self.folder.glob('usb-note-*'))), 1)
        self.assertEqual(pin(self.folder/'switch-consumed.json'), original)
        self.assertFalse((self.folder/'consumed.json').exists())
        self.assertEqual(self.switch(uuid.uuid4())[0], 'deny')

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

    def test_reentry_requires_a_distinct_boot_after_entry(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        self.session(boot)
        with self.assertRaisesRegex(ValueError, 're-entry refusal'):
            self.proof()
        self.assertEqual(self.switch(boot)[0], 'deny')
        with self.assertRaisesRegex(ValueError, 're-entry refusal'):
            self.proof()

    def test_w3_replay_needs_child_and_pending_evidence(self):
        import uuid
        boot = uuid.uuid4()
        self.switch(boot)
        self.session(boot)
        self.assertEqual(self.switch(uuid.uuid4())[0], 'deny')
        self.assertEqual(len(self.proof()['observations']), 19)
        for i, field, replacement in ((16, -1, b'0 2147483649 1000 0'), (17, 2, 6), (18, 5, 40020)):
            path = self.folder / f'diag-{i:02d}.json'
            saved = read(path)
            packet = bytes.fromhex(saved['raw'])
            fields = list(owner._W12_RECORD.unpack(packet[40:]))
            fields[field] = replacement
            path.unlink()
            publish(path, dict(saved, raw=(packet[:40]+owner._W12_RECORD.pack(*fields)).hex()))
            with self.assertRaises(ValueError):
                self.proof()
            path.unlink()
            publish(path, saved)
        (self.folder/'stall-pending.json').unlink()
        with self.assertRaises((ValueError, OSError)):
            self.proof()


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
        self.assertEqual(m4.WATCHDOG_W12.previous_owner, 'workspace/private/outputs/s22plus-wdt-snapshot-attended-h0-20261213-1')
        self.assertNotEqual(m4.WATCHDOG_W12.owner, m4.WATCHDOG_W12.previous_owner)
        self.assertEqual(m4.WATCHDOG_W12.previous, 'de7bce5768122f90785e8764bb636b49b7d8f112bcd5c6c25236949f43191e6b')
        self.assertEqual(m4.WATCHDOG_W3.previous_owner, 'workspace/private/outputs/s22plus-wdt-w3-attended-h0-20261213-1')
        self.assertEqual(m4.WATCHDOG_W3.previous, '87f213c50b02a400c7a98de67ed426907173f88e7c9d7c58d2871a343a974811')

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
        self.assertIn(base / 'g0q_wdt_lifecycle.c', w12)
        self.assertNotIn(base / 'g0q_wdt_snapshot.c', w12)
        self.assertNotIn(base / 'g0q_smccc_observe.c', w12)
        self.assertNotIn(base / 'g0q_wdt_stall.c', w12)
        self.assertIn(base / 'g0q_wdt_lifecycle.c', w3)
        self.assertEqual(set(w3) - set(w12), {base / 'g0q_wdt_stall.c', base / 'handset/w3_init.c', base / 'handset/w3_transport.go'})
        for path in (*w12, *w3):
            if 's22plus_wdt_h0' in str(path):
                self.assertTrue(path.is_file(), path)

    def test_open_grant_refuses_foreign_w3_owner(self):
        image = dict(schema=m4.WATCHDOG_W3.schema, profile=task.profile.PROFILE, runtime_sources={})
        with ExitStack() as stack:
            stack.enter_context(mock.patch.object(task, 'private_path', side_effect=lambda root, p: Path(p)))
            stack.enter_context(mock.patch.object(task, 'pin', return_value={}))
            stack.enter_context(mock.patch.object(task, 'read', return_value=dict(N=image)))
            stack.enter_context(mock.patch.object(task, 'validate_task'))
            stack.enter_context(mock.patch.object(task.tasks, 'approval_text', return_value='a'))
            with self.assertRaisesRegex(SessionError, '^M4 requires its one exact owner$'):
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

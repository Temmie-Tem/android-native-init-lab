"""H0: the SESSION variant of the S22+ watchdog owner (autonomous session candidates).

Reuses the W12/W3 owner fixture; no device, no network. W12/W3 stay covered by
test_s22plus_watchdog_owner unchanged.
"""
import hashlib
import os
import socket
import threading
import unittest
import uuid
from unittest import mock

import test_s22plus_watchdog_owner as wo
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from s22plus_native_records_v3 import read
import s22plus_mainline_m4_v1 as m4


def session_guest(sock, *, boot, image_task, key, peer, steps, end='done'):
    """Handset side of a session candidate: dynamic pings, then disarm or a silent hang/bite."""
    try:
        request = wo.exact(sock, 40)
        nonce = request[8:]
        hello = b'W12HEL01' + image_task + nonce + os.urandom(32) + boot.encode() + wo.ROUTE
        signature = key.sign(b'S22-FYG8-USB-ROUTE-v1' + peer + nonce + boot.encode() + wo.ROUTE,
                             wo.ec.ECDSA(wo.hashes.SHA256()))
        sock.sendall(hello + bytes([len(signature)]) + signature)
        ctx = hashlib.sha256(hello + bytes([len(signature)]) + signature).digest()
        if wo.exact(sock, 40) != b'W12ALLOW' + ctx:
            return 'denied'
        for i in range(steps):
            sock.sendall(b'W12STEP1' + ctx + bytes([i]))
            if wo.exact(sock, 41)[:8] != b'W12CONT1':
                return 'stopped'
        if end == 'done':
            sock.sendall(b'W12DONE1' + ctx)
            return 'done'
        sock.shutdown(socket.SHUT_RDWR)          # the handset hangs or the watchdog bites
        return 'gone'
    except (EOFError, OSError):
        return 'closed'


class SessionExchangeTest(wo.OwnerFixture):
    variant = 'SESSION'

    def run_session(self, boot, steps, end='done', **events):
        host, device = socket.socketpair()
        result = {}
        worker = threading.Thread(target=lambda: result.setdefault('guest', session_guest(
            device, boot=str(boot), image_task=self.image_task, key=self.ec, peer=self.peer, steps=steps, end=end)))
        worker.start()
        try:
            outcome = owner.tls_exchange(wo.FakeTLS(host, self.cert), self.folder, self.meta, self.cert,
                                         on_event=lambda kind, value: events.get(kind, lambda v: None)(value))
        finally:
            host.close()
            worker.join(10)
            device.close()
        return outcome, result.get('guest')

    def test_dynamic_steps_until_the_post_experiment_disarm(self):
        boot = uuid.uuid4()
        self.assertEqual(self.switch(boot)[0], 'grant')
        self.assertEqual(read(self.folder / 'switch-consumed.json')['guest_ms'], 40000)
        outcome, guest = self.run_session(boot, 40)
        self.assertEqual((outcome, guest), ('completed', 'done'))
        facts = self.proof()
        self.assertEqual(facts['status'], m4.SESSION_STATUS)
        self.assertEqual((facts['session_end'], len(facts['progress_acknowledgements'])), ('DISARMED', 40))

    def test_hang_or_bite_records_the_loss_then_the_reentry_refusal(self):
        boot, reentry = uuid.uuid4(), uuid.uuid4()
        self.switch(boot)
        outcome, guest = self.run_session(boot, 5, end='hang')
        self.assertEqual(outcome, 'session-lost')
        lost = read(self.folder / 'session-lost.json')
        self.assertEqual((lost['steps'], lost['reason']), (5, 'EOFError'))
        self.assertEqual(self.switch(reentry)[0], 'deny')
        facts = self.proof()
        self.assertEqual((facts['session_end'], facts['reentry_refused'], facts['reentry_boots']),
                         ('CONNECTION_LOST', True, [str(reentry)]))

    def test_acknowledgements_stop_at_service_end(self):
        boot = uuid.uuid4()
        self.switch(boot)
        end = owner.service_end(self.folder)
        received = read(wo.Path(read(self.folder / 'switch-consumed.json')['received']['path']))
        self.assertEqual(end, received['at'] - 40000 * 10**6 + owner.SERVICE_END)
        with mock.patch.object(owner, 'service_end', return_value=0):
            outcome, guest = self.run_session(boot, 3)
        self.assertEqual((outcome, guest), ('stopped', 'stopped'))
        with self.assertRaises((ValueError, OSError, KeyError)):
            self.proof()

    def test_session_variant_needs_dynamic_steps(self):
        self.assertEqual(owner.variant_of(self.value), 'SESSION')
        with self.assertRaises(ValueError):
            owner.variant_of(dict(self.value, steps=14))
        self.assertEqual((owner.STEPS['W12'], owner.STEPS['W3']), (14, 3))
        self.assertEqual(owner.STATUS['SESSION'], m4.SESSION_STATUS)


class RegistrationVariantTest(unittest.TestCase):
    def test_session_rechecks_interface_before_departure(self):
        image = dict(schema=m4.SESSION_SCHEMA, qualification={'fixture': 'seal'})
        plan = dict(interface='fixture', ifindex=17)
        with mock.patch.object(m4, 'require_recovery_image') as recovery, \
                mock.patch.object(m4, 'verify', return_value='fixture'), \
                mock.patch.object(m4, 'read', return_value=dict(lan_plan=plan)), \
                mock.patch.object(owner.socket, 'if_nametoindex', return_value=18):
            with self.assertRaisesRegex(ValueError, 'Wi-Fi peer link changed'):
                m4.check_w12_wifi_interface(image)
            recovery.assert_called_once_with(image)

    def test_registration_requires_the_session_variant(self):
        import inspect
        self.assertIn("value['variant'] == 'SESSION'", inspect.getsource(m4.registration))


if __name__ == '__main__':
    unittest.main()

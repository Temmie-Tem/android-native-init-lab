"""In-memory and file-only STA1 controls. No handset access, calls or grants."""
import hashlib
import hmac
import socket
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path[:0] = [str(SRC), str(SRC/'scripts/revalidation'), str(SRC/'scripts/host_tools')]
import s22plus_early_station_v1 as station
from s22plus_native_records_v3 import pin
from mainline.s22plus_wdt_h0 import watchdog_owner


class StageTests(unittest.TestCase):
    def setUp(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.cert = MagicMock()
        self.cert.public_key.return_value = self.key.public_key()
        self.chain = b'a'*32

    def sign(self, body):
        return self.key.sign(b'S22-STATION-EVENT-v1'+self.chain+body, ec.ECDSA(hashes.SHA256()))

    def frame(self, n, code, stamp=500, tail=bytes(32)):
        return bytes([n, ord(code)]) + stamp.to_bytes(8, 'big') + tail

    def test_names_are_unique_and_match(self):
        self.assertEqual(len(station.STAGES), len(station.ORDER))
        self.assertEqual(len(set(station.ORDER)), 27)
        self.assertEqual(len(set(station.STAGES)), 27)
        self.assertEqual(station.ORDER[15:], b'wrapdolights')
        self.assertEqual(station.STAGES[20:22], ['lease-hook','lease-valid'])

    def test_accepted_chain_and_stop(self):
        for i, code in enumerate(station.ORDER):
            body = self.frame(i+1, chr(code), tail=b'1'*32 if code==115 else bytes(32))
            stop = self.frame(i+1, '!')
            station.stage(self.cert, self.chain, i, 500, stop, self.sign(stop))
            self.chain, _ = station.stage(self.cert, self.chain, i, 500, body, self.sign(body))

    def test_wrong_phase_and_missing_digest(self):
        for body in (self.frame(1,'A'), self.frame(2,'+'), self.frame(1,'+',tail=b'1'*32)):
            with self.assertRaises(ValueError):
                station.stage(self.cert, self.chain, 0, 0, body, self.sign(body))
        body = self.frame(27, 's')
        with self.assertRaises(ValueError):
            station.stage(self.cert, self.chain, 26, 0, body, self.sign(body))

    def test_expiry_and_regression(self):
        for stamp in (499, 150000):
            body = self.frame(1, '+', stamp=stamp)
            with self.assertRaises(ValueError):
                station.stage(self.cert, self.chain, 0, 500, body, self.sign(body))

    def test_wrong_prior_chain_or_signature(self):
        body = self.frame(1, '+')
        with self.assertRaises(ValueError):
            station.stage(self.cert, b'x'*32, 0, 0, body, self.sign(body))
        with self.assertRaises(ValueError):
            station.stage(self.cert, self.chain, 0, 0, body, self.sign(body)[:-1])

    def test_short_reads_cannot_create_event(self):
        peer = MagicMock()
        peer.recv.side_effect = [b'part',b'']
        with self.assertRaises(ValueError):
            station.exact(peer,42)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.boot = str(uuid.uuid4())
        self.secret, self.binding = b'k'*32, b't'*32
        for name, data in [('key', self.secret),('task',self.binding)]:
            (self.root/name).write_bytes(data)
        self.plan = dict(host='192.0.2.1/24',interface='synthetic',ifindex=55)
        self.value = dict(wifi_key=pin(self.root/'key'),binding=pin(self.root/'task'),lan_plan=self.plan)
        self.raw = self.request()
        self.expected = station.digest(self.raw)

    def request(self, *, ms=100, purpose=b'FYG8-STATION-1', boot=None, key=None):
        msg = (b'S22APTQ1\x05' + uuid.UUID(boot or self.boot).bytes + b'n'*32 + self.binding +
               b'\x00\x29\x01' + ms.to_bytes(8, 'big') + hashlib.sha256(purpose).digest())
        return msg+hmac.digest(key or self.secret,msg,'sha256')

    def test_station_only_datagram(self):
        station.check_packet(self.value,self.boot,self.raw,'192.0.2.2',self.expected)
        self.assertNotEqual(self.raw[100:132], watchdog_owner.PURPOSE)

    def test_packet_rejects_foreign_boot_purpose_and_key(self):
        for raw in (self.request(boot=str(uuid.uuid4())), self.request(key=b'x'*32),
                    self.request(ms=150000), self.request(purpose=b'W12/USB-route/1'), self.raw[:-1]):
            with self.assertRaises(ValueError):
                station.check_packet(self.value,self.boot,raw,'192.0.2.2',station.digest(raw))

    def test_wrong_hash_and_addresses(self):
        for ip in ('192.0.2.1','192.0.2.0','192.0.2.255','198.51.100.2'):
            with self.assertRaises(ValueError):
                station.check_packet(self.value,self.boot,self.raw,ip,self.expected)
        with self.assertRaises(ValueError):
            station.check_packet(self.value,self.boot,self.raw,'192.0.2.2',bytes(32))

    def test_receiver_uses_sealed_host_not_local_alias(self):
        with patch.object(socket,'if_nametoindex',return_value=55), patch.object(socket,'socket') as s:
            station.receiver(self.plan)
            s.return_value.bind.assert_called_once_with(('192.0.2.1',48479))
        with patch.object(socket,'if_nametoindex',return_value=56), patch.object(socket,'socket') as s:
            with self.assertRaises(ValueError):
                station.receiver(self.plan)
            s.assert_not_called()

    def test_no_packet_is_not_receipt(self):
        s = MagicMock()
        s.recvfrom.side_effect = TimeoutError
        station.listen(s,self.value,self.boot,self.expected,lambda: None,self.root)
        self.assertFalse((self.root/'received.json').exists())
        s.sendto.assert_not_called()

    def test_udp_receive_only_and_one_receipt(self):
        s = MagicMock()
        s.recvfrom.side_effect = [(b'wrong',('192.0.2.2',53101)),(self.raw,('192.0.2.2',53102))]
        with patch.object(socket,'if_nametoindex',return_value=55):
            station.listen(s,self.value,self.boot,self.expected,lambda: None,self.root)
        self.assertTrue((self.root/'received.json').is_file())
        s.sendto.assert_not_called()
        s.send.assert_not_called()

    def test_durable_write_failure_stops_before_go(self):
        tls,cert = MagicMock(),MagicMock()
        tls.version.return_value = 'TLSv1.3'
        tls.session_reused = False
        tls.getpeercert.return_value = b'peer'
        cert.fingerprint.return_value = station.digest(b'peer')
        tls.recv.side_effect = [bytes(972)+b'\x01', b'X']
        with patch.object(station,'hello_info',return_value=(self.boot,b'a'*32)), \
                patch.object(station,'publish',side_effect=FileExistsError):
            with self.assertRaises(FileExistsError):
                station.exchange(tls,MagicMock(),cert,self.value,self.root,lambda: None,{})
        self.assertEqual(tls.sendall.call_count,1)
        self.assertTrue(tls.sendall.call_args.args[0].startswith(b'STAREQ01'))

    def test_resumed_tls_refused(self):
        tls=MagicMock()
        tls.version.return_value='TLSv1.3'
        tls.session_reused=True
        with self.assertRaises(ValueError):
            station.exchange(tls,None,None,self.value,self.root,lambda: None,{})
        tls.sendall.assert_not_called()


if __name__ == '__main__':
    unittest.main()

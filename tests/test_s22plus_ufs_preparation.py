"""Pre-payload diagnostics must belong to this peer, boot, GO, rate and stage."""
import hashlib
import io
import struct
import unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import patch

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from mainline.s22plus_native_data_backup_h0 import receive_tls as rx


class PrepTests(unittest.TestCase):
    def setUp(self):
        self.key=ec.generate_private_key(ec.SECP256R1())
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'offline-fixture')])
        now=datetime.now(timezone.utc)
        self.cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name)
                   .public_key(self.key.public_key()).serial_number(1).not_valid_before(now)
                   .not_valid_after(now+timedelta(hours=1)).sign(self.key,hashes.SHA256()))
        self.peer=self.cert.fingerprint(hashes.SHA256())
        self.nonce=bytes(range(32))
        self.boot=b'12345678-1234-4234-a234-123456789abc'
        self.rate=struct.pack('>Q',3000000)
        self.sock=type('Peer',(),{'timeout':125,'gettimeout':lambda s:s.timeout,
                                   'settimeout':lambda s,t:setattr(s,'timeout',t)})()

    def frame(self,stage,ms,reason=0,error=0,report_error=0,rc=0,step=0):
        raw=struct.pack('<IIQiiii',stage,reason,ms,error,report_error,rc,step)
        signature=self.key.sign(b'S22-FYG8-UFS-PREP-v1'+self.peer+self.nonce+self.boot+self.rate+raw,
                                ec.ECDSA(hashes.SHA256()))
        return b'S22BKUF1'+raw+bytes([len(signature)])+signature

    def parse(self,stream):
        self.events=[]
        rx.receive_prep(io.BytesIO(stream),self.sock,self.cert,self.nonce,self.boot,self.rate,self.events.append)

    def test_physical_worker_failure_and_partition_timeout_remain_separate(self):
        data=self.frame(1,700)+self.frame(2,60001)+self.frame(3,210004,rc=-110,step=5)
        with self.assertRaisesRegex(ValueError,'partition_receipt_timeout'):
            self.parse(data+self.frame(4,300001,4,19))
        self.assertEqual(self.events[2]['worker_rc'],-110)
        self.assertEqual(self.events[-1]['errno'],19)
        self.assertEqual(self.sock.gettimeout(),125)
        with self.assertRaisesRegex(ValueError,'contradicts'):
            self.parse(data+self.frame(4,250000))

    def test_order_binding_and_deadlines(self):
        first=self.frame(1,900)
        with self.assertRaisesRegex(ValueError,'stage or guest clock'):
            self.parse(first+self.frame(3,60100))
        with self.assertRaisesRegex(ValueError,'before floor'):
            self.parse(first+self.frame(2,59999))
        with self.assertRaisesRegex(ValueError,'premature'):
            self.parse(first+self.frame(2,60000)+self.frame(3,60100,rc=-19,step=5)+self.frame(4,61000,4,19))
        self.nonce=bytes(reversed(self.nonce))
        with self.assertRaises(InvalidSignature):
            self.parse(first)
        self.assertEqual(self.events,[])
        self.assertEqual(self.sock.gettimeout(),125)

    def test_local_absolute_budget_and_verified_partial_result(self):
        first=self.frame(1,1000)
        with patch.object(rx.time,'clock_gettime_ns',side_effect=[0,1,2,316_000_000_000]):
            with self.assertRaises(TimeoutError):
                self.parse(first)
        self.assertEqual([e['stage'] for e in self.events],['go_received'])
        self.assertEqual(self.sock.gettimeout(),125)

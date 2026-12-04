"""A signed USB switch report is saved and semantically checked before calibration."""
from datetime import datetime, timedelta, timezone
import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from mainline.s22plus_native_data_backup_h0.receive_tls import admit_route,receive,verify_route_signature


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.key=ec.generate_private_key(ec.SECP256R1())
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'H0')])
        now=datetime.now(timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(self.key.public_key())
              .serial_number(2).not_valid_before(now).not_valid_after(now+timedelta(hours=1)).sign(self.key,hashes.SHA256()))
        self.der=cert.public_bytes(serialization.Encoding.DER)
        self.peer=hashlib.sha256(self.der).digest()
        self.cert=cert
        self.nonce=bytes(range(32))
        self.boot=b'12345678-1234-4234-a234-123456789abc'

    def signature(self,raw):
        return self.key.sign(b'S22-FYG8-USB-ROUTE-v1'+self.peer+self.nonce+self.boot+raw,ec.ECDSA(hashes.SHA256()))

    def test_signed_impossible_or_uncertain_record_stops_before_calibration(self):
        for fields,expected in [({35:2},'more than one'),({32:33},'command count'),({35:1,40:11},'expired start'),
                                 ({35:1,40:1},'without an identified adapter')]:
            raw=bytearray(832)
            raw[0],raw[4]=2,1
            for off,val in fields.items():raw[off]=val
            sig=self.signature(bytes(raw))
            wire=b'S22BKHEL'+self.peer+self.nonce+self.boot+b'S22BKMX1'+raw+bytes([len(sig)])+sig
            writes=[];routes=[]
            class Peer:
                def version(peer):return 'TLSv1.3'
                def getpeercert(peer,binary_form):return self.der
                def sendall(peer,data):writes.append(data)
                def makefile(peer,mode):return io.BytesIO(wire)
            with self.subTest(fields=fields), tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'staging'
                with self.assertRaisesRegex(ValueError,expected):
                    receive(Peer(),path,self.peer,nonce=self.nonce,on_route=routes.append)
                self.assertEqual(writes,[b'S22BKREQ'+self.nonce])
                self.assertEqual(len(routes),1)
                self.assertFalse(path.exists())

    def test_absent_adapter_snapshot_and_signature(self):
        raw=struct.pack('<II',2,1)+bytes(824)
        record=dict(raw=raw.hex(),peer=self.peer.hex(),boot_id=self.boot.decode(),
                    nonce=self.nonce.hex(),signature=self.signature(raw).hex())
        verify_route_signature(self.cert,record)
        self.assertEqual(admit_route(record)['adapter'],'adapter-absent')
        from cryptography.exceptions import InvalidSignature
        with self.assertRaises(InvalidSignature):
            verify_route_signature(self.cert,dict(record,nonce=(bytes(32)).hex()))

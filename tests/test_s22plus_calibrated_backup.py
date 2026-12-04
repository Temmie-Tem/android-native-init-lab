"""Offline checks for the one-run backup binding and independent sparse transcript verification."""
from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import unittest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from mainline.s22plus_native_data_backup_h0 import model_receive, receive_tls
import s22plus_mainline_backup_v1 as backup
import s22plus_mainline_profile_v1 as profile
from s22plus_native_adapter_v3 import before_window_transfer


class BackupTests(unittest.TestCase):
    def test_backup_reserves_arrival_and_original_a_health(self):
        image = dict(schema=backup.SCHEMA, profile=profile.PROFILE,
                     ap=dict(sha256=backup.AP), qualification=dict(sha256=backup.SEALED))
        grant = dict(deadline_ns=1_610_000_000_005)
        self.assertTrue(profile.timed_return(image))
        before_window_transfer(image,grant,5)
        with self.assertRaises(ValueError):
            before_window_transfer(image,grant,6)
        with self.assertRaises(ValueError):
            before_window_transfer(dict(image,ap=dict(sha256='0'*64)),grant,0)

    def test_reopen_and_derive_signed_transcript(self):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'offline')])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(1).not_valid_before(now).not_valid_after(now+timedelta(hours=1)).sign(key,hashes.SHA256()))
        nonce = bytes(range(32))
        boot = '12345678-1234-4234-a234-123456789abc'
        rate = 1_000_000
        data = bytes(range(256))*16
        peer = cert.fingerprint(hashes.SHA256())
        gate = 'virtio-ro-zero-writes'
        digest = hashlib.sha256(peer + nonce + boot.encode() + struct.pack('>Q',rate))
        for n in (1,2):
            digest.update(b'S22BKH01'+struct.pack('<IIII',n,1,2,1)+data)
        digest.update(gate.encode())
        signature = key.sign(b'S22-FYG8-BACKUP-FINAL-v1'+digest.digest(),ec.ECDSA(hashes.SHA256()))
        proof = dict(server_sha256=peer.hex(),boot_id=boot,nonce=nonce.hex(),calibrated_Bps=rate,
                     allocation=[[2,1]],ranges=1,blocks=1,source_sha256=hashlib.sha256(struct.pack('<QQ',2,1)+data).hexdigest(),
                     transcript_sha256=digest.hexdigest(),signature=signature.hex(),gate=gate)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'partial.ext4'
            with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
                f.truncate(model_receive.BLOCKS*4096)
                f.seek(2*4096)
                f.write(data)
            self.assertEqual(receive_tls.verify_saved(path,proof,cert),proof['source_sha256'])
            for change in (dict(boot_id=boot[::-1]),dict(calibrated_Bps=rate+1),dict(allocation=[[3,1]]),
                           dict(source_sha256='0'*64),dict(gate='different')):
                with self.subTest(change=change),self.assertRaises(ValueError):
                    receive_tls.verify_saved(path,dict(proof,**change),cert)
            with path.open('r+b') as f:
                f.seek(2*4096)
                f.write(b'x')
            with self.assertRaises(ValueError):
                receive_tls.verify_saved(path,proof,cert)

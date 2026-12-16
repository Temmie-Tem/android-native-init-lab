"""Offline boundary checks for early USB service admission. No USB, sockets or handsets."""
import hashlib
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

SRC = Path(__file__).resolve().parents[1] / 'workspace/public/src'
sys.path[:0] = [str(SRC),str(SRC/'scripts/revalidation'),str(SRC/'scripts/host_tools')]
import s22plus_v2_service_start as startup
from s22plus_native_records_v3 import publish
from mainline.s22plus_wdt_h0 import watchdog_owner as owner


class ServiceStart(unittest.TestCase):
    def setUp(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.cert = Mock()
        self.cert.public_key.return_value = self.key.public_key()
        self.chain = hashlib.sha256(b'fixture').digest()

    def frame(self,index,time=33000,domain=b'FYG8-SERVICE-START-v1',payload=None):
        if payload is None:
            payload = b'd'*32 if index==26 else bytes(32)
        raw = bytes([index+1,startup.CODES[index]])+time.to_bytes(8,'big')+payload
        signature = self.key.sign(domain+self.chain+raw,ec.ECDSA(hashes.SHA256()))
        return raw,signature

    def test_all_steps_and_wrong_boot_context(self):
        for i in range(28):
            frame=self.frame(i)
            with self.assertRaises(ValueError):
                startup.event(self.cert,bytes(32),i,32000,*frame)
            self.chain,stamp=startup.event(self.cert,self.chain,i,32000,*frame)
            self.assertEqual(stamp,33000)
        self.assertEqual(startup.LABELS[-3:],['request-start','send-accepted','ready-reply-verified'])

    def test_old_domain_and_old_purpose(self):
        self.assertNotEqual(owner.PURPOSE,startup.PURPOSE)
        with self.assertRaises(ValueError):
            startup.event(self.cert,self.chain,0,0,*self.frame(0,domain=b'S22-STATION-EVENT-v1'))

    def test_payload_identity_and_time(self):
        for i,payload in [(26,bytes(32)),(25,b'd'*32),(27,b'd'*32)]:
            with self.assertRaises(ValueError):
                startup.event(self.cert,self.chain,i,32000,*self.frame(i,payload=payload))
        for stamp,prior in [(31999,0),(33000,33001),(120000,119999)]:
            with self.assertRaises(ValueError):
                startup.event(self.cert,self.chain,0,prior,*self.frame(0,stamp))

    def test_truncated_reordered_and_extra(self):
        raw,sig=self.frame(27)
        for i,b,k in [(26,raw,sig),(28,raw,sig),(27,raw[:-1],sig),(27,raw,sig[:-1])]:
            with self.assertRaises(ValueError):
                startup.event(self.cert,self.chain,i,0,b,k)

    def test_station_permit_requires_exact_identity_and_stage(self):
        meta=dict(station_start='USB1',task='one',image='fixture')
        with TemporaryDirectory() as root:
            p=Path(root)
            publish(p/'start-permit.json',dict(task='one',image='fixture',boot='boot',at=50))
            self.assertFalse(startup.valid_ready(p,meta,'boot',45000))
            publish(p/'start-25.json',dict(ms=45000,at=70))
            self.assertTrue(startup.valid_ready(p,meta,'boot',45000))
            for boot,stamp in [('other',45000),('boot',44999),('boot',105000)]:
                self.assertFalse(startup.valid_ready(p,meta,boot,stamp))
            for name in ('task','image'):
                self.assertFalse(startup.valid_ready(p,dict(meta,**{name:'other'}),'boot',45000))

    def test_no_restart_on_expired_precondition(self):
        with TemporaryDirectory() as root:
            p=Path(root)
            hello=publish(p/'hello.json',dict(hello='00'))
            tls=Mock()
            with self.assertRaises(ValueError):
                startup.exchange(tls,p,{'last_permit_ns':1},self.cert,hello,'boot',lambda t:False)
            self.assertFalse((p/'start-permit.json').exists())
            tls.sendall.assert_not_called()


if __name__=='__main__':
    unittest.main()

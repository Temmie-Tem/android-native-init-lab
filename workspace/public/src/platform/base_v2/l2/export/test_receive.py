"""Offline receiver fault cases. Only disposable VM credentials."""
import io
import json
from pathlib import Path
import ssl
import struct
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch, MagicMock

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization

import receive as pc


class Input(io.BytesIO):
    def getpeercert(self,binary_form):
        return self.pin

    def write(self,data):
        return len(data)


class Receiver(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=pc.WORK)
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name)
        keys=pc.WORK/'vm/keys'
        self.keys={k:keys/k for k in ('client.key','client.crt','server.crt')}
        _,self.cert=pc.context(self.keys)
        self.key=serialization.load_pem_private_key((keys/'server.key').read_bytes(),None)
        self.content=b'a'*pc.CHUNK+b'b'
        self.m=dict(Version=1,Boot='fixture',Gate=[0,7,0,0,0],Bytes=len(self.content),
                    Chunks=[pc.sha256(d).hexdigest() for d in (self.content[:-1],b'b')],
                    SHA256=pc.sha256(self.content).hexdigest(),Files=[[]])

    def signed(self):
        data=json.dumps(self.m).encode()
        return data+self.key.sign(data)

    def frame(self,data):
        h=self.signed()
        channel=Input(struct.pack('>I',len(h)-64)+h+data)
        channel.pin=self.cert.public_bytes(serialization.Encoding.DER)
        return channel

    def test_member_mismatch(self):
        source=pc.WORK/'donor/files.tar'
        self.m.update(Bytes=source.stat().st_size,
                      SHA256='f52a8053df3d8414b88bd7b72b852481b79b7cb4e61c2fbd5850810d4bbb7943')
        with self.assertRaisesRegex(ValueError,'file manifest'):
            pc.verify_archive(source,self.m)

    def test_mismatched_server(self):
        stream=self.frame(b'')
        stream.pin=b'other'
        with self.assertRaisesRegex(ValueError,'server pin'):
            pc.fetch(stream,self.cert,'fixture',self.out)

    def test_bad_signature(self):
        h=self.signed()
        with self.assertRaises(InvalidSignature):
            pc.verify_manifest(h[:-1]+bytes([h[-1]^1]),self.cert,'fixture')

    def test_boot(self):
        with self.assertRaisesRegex(ValueError,'wrong boot'):
            pc.verify_manifest(self.signed(),self.cert,'other')

    def test_write(self):
        self.m['Gate'][0]=1
        with self.assertRaisesRegex(ValueError,'guard'):
            pc.verify_manifest(self.signed(),self.cert,'fixture')

    def test_changed_snapshot(self):
        pc.save(self.out/'manifest.signed',self.signed())
        self.m['Gate'][1]+=1
        with self.assertRaisesRegex(ValueError,'snapshot changed'):
            pc.fetch(self.frame(b''),self.cert,'fixture',self.out)

    def test_changed_prefix(self):
        pc.save(self.out/'files.part',bytes(pc.CHUNK))
        with self.assertRaisesRegex(ValueError,'prefix'):
            pc.fetch(self.frame(b'b'),self.cert,'fixture',self.out)

    def test_corrupt_chunk(self):
        with self.assertRaisesRegex(ValueError,'chunk'):
            pc.fetch(self.frame(bytes(pc.CHUNK)),self.cert,'fixture',self.out)
        self.assertEqual((self.out/'files.part').stat().st_size,0)
        self.assertFalse((self.out/'files.tar').exists())

    def test_truncation(self):
        with self.assertRaises(EOFError):
            pc.fetch(self.frame(self.content[:-2]),self.cert,'fixture',self.out)
        self.assertEqual((self.out/'files.part').stat().st_size,0)

    def test_symlink_parent(self):
        path=self.out/'test.tar'
        with tarfile.open(path,'w') as f:
            for name,kind in (('.',b'5'),('./dir',b'2'),('./dir/item',b'0')):
                h=tarfile.TarInfo(name)
                h.type=kind
                if kind==b'2':
                    h.linkname='../elsewhere'
                f.addfile(h)
        with self.assertRaisesRegex(ValueError,'unsafe'):
            pc.members(path)

    def test_fallback(self):
        routes=[('primary','local'),('second','other')]
        with patch.object(pc.socket,'create_connection',side_effect=[TimeoutError(),MagicMock()]) as conn, \
             patch.object(pc,'context',return_value=(MagicMock(),self.cert)), \
             patch.object(pc,'fetch') as fetch,patch.object(pc.time,'sleep'):
            pc.download(self.out,self.keys,'fixture',routes,time.monotonic()+10)
            self.assertEqual([(c.args[0][0],c.kwargs['source_address'][0]) for c in conn.call_args_list],routes)
            fetch.assert_called_once()

    def test_auth_failure_stops(self):
        with patch.object(pc.socket,'create_connection',side_effect=ssl.SSLCertVerificationError()) as conn:
            with self.assertRaises(ssl.SSLCertVerificationError):
                pc.download(self.out,self.keys,'fixture',[('a','b')],time.monotonic()+10)
            conn.assert_called_once()


if __name__=='__main__':
    unittest.main()

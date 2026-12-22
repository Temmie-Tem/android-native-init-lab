"""No network. Exercise the PC endpoint against segmented verified bodies."""
import hmac
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"workspace/public/src/platform/load72_h0"
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import lab_pc
    import load72


class Stream:
    def __init__(self, boot, key, bad=False):
        self.body = (boot*(lab_pc.MIB//36+1))[:lab_pc.MIB]
        self.got = []
        self.timeout = 6
        self.data = iter(self.trial(boot,key,bad))
        self.buf = b""

    def trial(self, boot, key, bad):
        yield hmac.digest(key,b"phone","sha256")
        for i,(direction,n) in enumerate(load72.STEPS,1):
            total = 27 if direction else 0
            for _ in range(total):
                yield b"T" if direction==1 else b"R"
                if direction==1:
                    yield self.body if not bad else bytes(len(self.body))
            stamp = 60000+i*50000
            payload = struct.pack("<16I",direction,n,45000,0,42000,34000,total,total,
                                  2000 if direction else 0, int(n>0),int(n>1),
                                  42000*int(n>0),41000*int(n>1),0,200 if n else 0,stamp-50)
            data = load72.HEADER.pack(b"LD72",boot,i,stamp,45010,0,0,len(payload))+payload
            yield data+hmac.digest(key,data,"sha256")

    def sendall(self, data):
        if len(data)==lab_pc.MIB and data!=self.body:
            raise ValueError("RX")
        self.got.append(len(data))

    def settimeout(self,n):
        self.timeout = n

    def gettimeout(self):
        return self.timeout

    def recv_into(self, buf):
        if not self.buf:
            self.buf = memoryview(next(self.data,b""))
        n = min(len(buf),len(self.buf),65535)
        buf[:n] = self.buf[:n]
        self.buf = self.buf[n:]
        return n

    def recv(self,n):
        return bytes(self.buf) or next(self.data,b"")


class Study(unittest.TestCase):
    def setUp(self):
        self.wifi, self.binding = os.urandom(32), os.urandom(32)
        self.boot = str(uuid.uuid4()).encode()
        msg = b"BV2ROUTE"+self.boot+os.urandom(20)
        self.route = msg+hmac.digest(self.wifi,msg,"sha256")
        self.key = lab_pc.session(self.wifi,self.binding,self.route)[1]
        self.out = self.enterContext(tempfile.TemporaryFile(dir=ROOT/"workspace/private/scratch"))

    def test_pc_reassembles_split_records(self):
        stream = Stream(self.boot,self.key)
        rows = lab_pc.load(stream,self.out,self.boot,self.key,300,lambda: None)
        self.assertEqual([r["whole"] for r in rows],[27,27,0,0,27,27])
        self.assertEqual(stream.got,[32]+([1]*27+[lab_pc.MIB]*27)*2)
        self.assertEqual(self.out.tell(),960)

    def test_corrupt_body_not_acknowledged(self):
        stream = Stream(self.boot,self.key,True)
        with self.assertRaisesRegex(ValueError,"bad TX"):
            lab_pc.load(stream,self.out,self.boot,self.key,300,lambda: None)
        self.assertEqual(stream.got,[32])

    def test_foreign_binding_or_bad_route(self):
        with self.assertRaises(ValueError):
            lab_pc.session(self.wifi,self.binding,self.route[::-1])
        _,other = lab_pc.session(self.wifi,os.urandom(32),self.route)
        stream = Stream(self.boot,other)
        with self.assertRaisesRegex(ValueError,"phone binding"):
            lab_pc.load(stream,self.out,self.boot,self.key,300,lambda: None)
        self.assertFalse(stream.got)

    def test_guard_loss(self):
        stream = Stream(self.boot,self.key)
        def stop():
            raise ValueError("lost")
        with self.assertRaisesRegex(ValueError,"lost"):
            lab_pc.load(stream,self.out,self.boot,self.key,300,stop)
        self.assertEqual(stream.got,[32])

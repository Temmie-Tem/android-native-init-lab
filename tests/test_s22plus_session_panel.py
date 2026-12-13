"""Host-only tests for one optional panel report on the authenticated SESSION channel."""
import hashlib
import io
import os
import socket
import threading
import unittest
import uuid

import test_s22plus_watchdog_owner as wo
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from s22plus_native_records_v3 import publish, read, verify


class Stream(io.BytesIO):
    def recv(self, count):
        return self.read(min(count, 17))


class SessionPanelTests(wo.OwnerFixture):
    variant = 'SESSION'

    def panel(self):
        self.value['runtime_sources'][owner.PANEL_MODULE] = dict(sha256=owner.PANEL_R4)
        # Recreate only this synthetic fixture's initial owner.
        (self.folder/'owner.json').unlink()
        bound = {k:self.meta[k] for k in ('operation','from_ns','end_ns')}
        self.meta = owner.open_owner(self.folder, request=self.request, value=self.value, cert=self.cert,
                                     grant=read(verify(self.grant)), bound=bound)
        self.assertIs(self.meta['panel_r4'], True)

    def test_exact_carrier(self):
        self.assertNotIn('panel_r4', self.meta)
        self.panel()
        self.assertFalse(owner._panel_r4(dict(self.value, variant='W3')))
        self.value['runtime_sources'][owner.PANEL_MODULE]['sha256'] = '0'*64
        self.assertFalse(owner._panel_r4(self.value))

    def test_bounded_one_way_raw_record(self):
        context = os.urandom(32)
        prefix = b'W12PNL01'+context
        for data in [prefix+b'\0\0',prefix+b'\6\0',prefix+b'\0\2ar',prefix+b'\0\2\n\n',
                     b'W12PNL01'+os.urandom(32)+b'\0\2a\n']:
            with self.assertRaises(ValueError):
                owner._panel_read(Stream(data),self.folder,context,1,lambda t: True)
        good = prefix+b'\0\2a\n'
        with self.assertRaises(ValueError):
            owner._panel_read(Stream(good),self.folder,context,1,lambda t: False)
        with self.assertRaises(EOFError):
            owner._panel_read(Stream(good[:-1]),self.folder,context,1,lambda t: True)
        self.assertFalse((self.folder/'panel-r4.json').exists())
        owner._panel_read(Stream(good),self.folder,context,1,lambda t: True)
        with self.assertRaises(FileExistsError):
            owner._panel_read(Stream(good),self.folder,context,1,lambda t: True)

    def test_receipt_slot_and_context(self):
        permit = dict(context='01'*32)
        steps = [dict(at=10),dict(at=20)]
        p = self.folder/'panel-r4.json'
        for at, ctx in [(9,permit['context']),(21,permit['context']),(11,'00'*32)]:
            publish(p,dict(context=ctx,at=at,raw=b'DONE\n'.hex()))
            with self.assertRaises(ValueError):
                owner._panel_receipt(self.folder,permit,steps,100)
            p.unlink()
        receipt = publish(p,dict(context=permit['context'],at=11,raw=b'READ-ERROR -5\n'.hex()))
        self.assertEqual(owner._panel_receipt(self.folder,permit,steps,100), receipt)
        for order in ([],steps[:1]):
            with self.assertRaises(ValueError):
                owner._panel_receipt(self.folder,permit,order,100)

    def test_exchange_and_replay_preserve_negative_panel_result(self):
        self.panel()
        boot = uuid.uuid4()
        self.assertEqual(self.switch(boot)[0], 'grant')
        raw = b'LOAD-ERROR -19\n'
        a,b = socket.socketpair()
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        a.settimeout(5)
        b.settimeout(5)
        returned = []
        def guest():
            nonce = wo.exact(b,40)[8:]
            hello = b'W12HEL01'+self.image_task+nonce+os.urandom(32)+str(boot).encode()+wo.ROUTE
            sig = self.ec.sign(b'S22-FYG8-USB-ROUTE-v1'+self.peer+nonce+str(boot).encode()+wo.ROUTE,
                               wo.ec.ECDSA(wo.hashes.SHA256()))
            hello += bytes([len(sig)])+sig
            ctx = hashlib.sha256(hello).digest()
            b.sendall(hello)
            returned.append(wo.exact(b,40) == b'W12ALLOW'+ctx)
            for i in range(2):
                b.sendall(b'W12STEP1'+ctx+bytes([i]))
                returned.append(wo.exact(b,41) == b'W12CONT1'+ctx+bytes([i]))
                if i==0:
                    b.sendall(b'W12PNL01'+ctx+len(raw).to_bytes(2,'big')+raw)
            b.sendall(b'W12DONE1'+ctx)
        worker = threading.Thread(target=guest)
        worker.start()
        try:
            status = owner.tls_exchange(wo.FakeTLS(a,self.cert),self.folder,self.meta,self.cert)
        finally:
            worker.join(10)
        self.assertEqual(status,'completed')
        self.assertEqual(returned,[True,True,True])
        facts = self.proof()
        self.assertEqual(facts['session_end'],'DISARMED')
        self.assertEqual(bytes.fromhex(read(verify(facts['panel_report']))['raw']),raw)
        self.assertNotIn('panel_off',facts)
        del self.value['runtime_sources'][owner.PANEL_MODULE]
        with self.assertRaisesRegex(ValueError,'panel carrier differs'):
            self.proof()

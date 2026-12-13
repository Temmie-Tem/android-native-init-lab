"""Offline CPU idle A/B telemetry and negative controls, no device IO."""
import io
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from mainline.s22plus_wdt_h0.session import idle_report
from s22plus_native_records_v3 import read, verify


class Stream(io.BytesIO):
    def recv(self, n):
        return self.read(min(13,n))


def sample(mode, n, rejected=False):
    stamp = 80000+n*60000
    deep = mode=='deep' and not rejected
    return [stamp,0,stamp+5,stamp+16,25762,245,20480,52000,65520] + [
        v for cpu in range(8) for v in
        [100*n,10000000*n,200*n if deep else 0,40000000*n if deep else 0,10*n if rejected else 0]]


def frame(mode='deep', rejected=False, edit=None):
    row=[int(mode=='deep'),0,13,2,7 if mode=='deep' else 3]+sample(mode,0,rejected)+sample(mode,1,rejected)
    if edit:
        i,value=edit
        row[i]=value
    return ('I1 '+' '.join(map(str,row))+'\n').encode()


class IdleReportTests(unittest.TestCase):
    def setUp(self):
        patch=mock.patch.object(idle_report, 'calibration',return_value={25762:245})
        patch.start()
        self.addCleanup(patch.stop)

    def test_measurement(self):
        a=idle_report.decode(frame('wfi'),'wfi',30)
        self.assertEqual((a['deep_cpus'],a['deep_entries']),(0,0))
        b=idle_report.decode(frame(),'deep',30)
        self.assertEqual((b['deep_cpus'],b['deep_entries'],b['duration_ms']),(8,1600,60000))
        self.assertAlmostEqual(b['deep_core_time_percent'],66.667)
        self.assertEqual(b['battery'][0]['current_ua'],-12500)
        self.assertEqual(b['battery'][0]['battery_deci_c'],245)
        r=idle_report.decode(frame(rejected=True),'deep',30)
        self.assertEqual((r['deep_cpus'],r['rejected']),(0,80))

    def test_unavailable_does_not_become_success(self):
        for code in range(1,13):
            value=idle_report.decode(f'I1 1 {code} 10 0 0\n'.encode(),'deep',20)
            self.assertEqual(value['status'],'UNAVAILABLE')
            self.assertNotIn('deep_cpus',value)

    def test_malformed_and_wrong_intervals(self):
        for k,v in [(0,0),(2,0),(2,17),(3,1),(4,1),(4,3),(4,0),(5,0),(6,-5),(7,85000),(8,79000),
                    (9,25761),(10,246),(11,65536),(12,10),(13,-1),(14,200),
                    (54,145001),(56,159000),(64,65000000),(66,60000000)]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                idle_report.decode(frame(edit=(k,v)),'deep',30)
        for raw in (frame()[:-1],frame()+b'\n',b'I1 1 0 1 2 0\n',frame().replace(b' 0 ',b' -0 ',1)):
            with self.assertRaises(ValueError):
                idle_report.decode(raw,'deep',30)
        with self.assertRaises(ValueError):
            idle_report.decode(frame('wfi',edit=(16,1)),'wfi',30)


class IdleWireTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        self.ctx=b'K'*32
        self.value=frame()
        self.wire=self.ctx+len(self.value).to_bytes(2,'big')+self.value
        self.permit=dict(context=self.ctx.hex())

    def test_mode_is_opt_in(self):
        item=dict(variant='SESSION',runtime_sources={owner.PANEL_MODULE:dict(sha256=owner.PANEL_R4)})
        self.assertIsNone(owner._idle_mode(item))
        item['idle_mode']='deep'
        with self.assertRaises(ValueError):owner._idle_mode(item)
        item['runtime_sources']['pc-power/pc_service_power.ko']={}
        self.assertEqual(owner._idle_mode(item),'deep')
        for variant in ['W3','W12']:
            with self.assertRaises(ValueError):owner._idle_mode(dict(item,variant=variant))

    def test_raw_context_order_and_uniqueness(self):
        with mock.patch.object(owner,'clock',return_value=100):
            owner._idle_read(Stream(self.wire), self.folder, self.ctx,'deep',30)
        steps=[dict(at=90)]*30
        receipt=owner._idle_receipt(self.folder,self.permit,steps,dict(at=105),'deep')
        self.assertEqual(bytes.fromhex(read(verify(receipt))['raw']),self.value)
        with self.assertRaises(FileExistsError):
            owner._idle_read(Stream(self.wire), self.folder,self.ctx,'deep',30)
        for count,start,end,mode in [(29,90,105,'deep'),(30,101,105,'deep'),(30,90,99,'deep'),(30,90,105,'wfi')]:
            with self.assertRaises(ValueError):
                owner._idle_receipt(self.folder,self.permit,[dict(at=start)]*count,dict(at=end),mode)

    def test_truncation_and_foreign_data(self):
        for data in (self.ctx+b'\0\0',self.ctx+bytes([12,0]),b'Z'+self.wire[1:],
                     self.wire.replace(b'I1 1 ',b'I1 0 ',1),self.wire[:-1]+b'x'):
            with self.assertRaises(ValueError):
                owner._idle_read(Stream(data),self.folder,self.ctx,'deep',30)
        with self.assertRaises(EOFError):
            owner._idle_read(Stream(self.wire[:-1]),self.folder,self.ctx,'deep',30)
        self.assertFalse((self.folder/'idle.json').exists())

    def test_no_new_grant_on_unexpected_or_missing_report(self):
        with mock.patch.object(owner, 'service_end',return_value=100):
            for seq in (b'W12DONE1'+self.ctx,b'W12IDL01'+self.wire):
                with self.assertRaises(ValueError):
                    owner._session_steps(Stream(seq),self.folder,dict(end_ns=120,idle_mode='deep'),self.ctx,
                                         lambda t:True,lambda k,v:None)
        self.assertFalse((self.folder/'done.json').exists())

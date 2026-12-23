"""Offline six-hour BV21 client, signed producer/replay and lean recovery tests."""
from contextlib import nullcontext
import hmac
import ipaddress
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import uuid

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'workspace/public/src'
with patch.object(sys, 'path', [str(ROOT/'tests'), str(SRC/'scripts/revalidation'), *sys.path]):
    import test_s22plus_lean as old
    import test_s22plus_base_v2_registration as samples
    from test_s22plus_dsi0_panel_off import frame
    import s22plus_soak12h_owner_v1 as soak
    import bv21

lean, link = old.lean, old.bv
early = link.station
NS = lean.NS
DURATION = 21600


class SixHours(unittest.TestCase):
    """Advance the clock only on a scheduled wakeup. Use real wire decoders."""

    def setUp(self):
        self.enterContext(patch.dict(sys.modules, probe=soak.probe, bv21=bv21,
                                    s22plus_early_station_v1=early))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.now = NS
        self.enterContext(patch.object(soak, 'clock', self.tick))
        self.enterContext(patch.object(soak.probe, 'clock', self.tick))
        self.enterContext(patch.object(soak.time, 'sleep', self.advance))
        self.enterContext(patch.object(soak, 'host_boot', return_value='model'))
        self.key = bytes(range(32))
        self.boot = b'B'*16
        self.session = hmac.digest(self.key, b'SK02'+self.boot, 'sha256')
        self.route = b'BV2ROUTE'+str(uuid.UUID(bytes=self.boot)).encode()+b'x'*12+(50000).to_bytes(8,'big')
        self.loss = range(0)
        self.fault = None
        self.bus = {}
        self.last = None

    def advance(self, seconds):
        self.now += int(seconds*NS)

    def tick(self):
        self.now += 1000
        return self.now

    def record(self, name, **data):
        return lean.publish(self.folder/(name+'.json'), data)

    def row(self, n):
        values = list(bv21.battery.ROW.unpack(samples.sample(n)))
        def put(field, value):
            values[soak.probe.FIELDS.index(field)] = value
        put('kicks', max(0, 6*(n-1)-1))
        if (n-1)*30 in self.loss:
            put('link', 0)
            put('rssi', 0)
            put('bitrate', 0)
        if self.fault=='false-floor' and n==721:
            put('soc',35)
        return bv21.battery.ROW.pack(*values)

    def exchange(self, obs, op, due):
        self.last = due
        self.assertFalse(obs.diagnostic or obs.banner)
        self.assertNotEqual(op,'W')
        if op=='H':
            obs.http_start = self.tick()
        if op=='U':
            obs.usb_start = self.tick()
            self.bus[due] = self.bus.get(due,0)+1
        token=f'{op}/{len(obs.ring.rows):08x}/{sum(obs.counts.values()):032x}'.encode()
        obs.counts[op]+=1
        obs.log(start=op,due=due,token=token.decode())
        if ((due in self.loss and op in 'HS') or
                (due==10800 and (self.fault=='battery' or self.fault=='usb' and op=='U'))):
            obs.log(end=op,raw='',error='TimeoutError')
            return None
        if op=='S':
            raw=b'SSH-2.0-OpenSSH_model\r\n'
        else:
            head,age,boot=due//30+1,due*1000+5000,self.boot
            if op=='A':
                head=age=0
            if op=='U' and self.fault=='reset' and due==10800:
                head=age=0
                boot=b'R'*16
            body=soak.probe.HEADER.pack(b'BV21',boot,head,age,0)
            if op=='A':
                body+=b''.join(x.ljust(32,b'\0') for x in
                    (b'0:0 1 2 3:schedutil\n',b'4:4 5 6:schedutil\n',b'7:7:schedutil\n'))+frame()
            if op=='U':
                body+=b''.join(self.row(n) for n in range(len(obs.ring.rows)+1,head+1))
            body+=hmac.digest(self.session,token+body,'sha256')
            raw=f'HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n'.encode()+body
        obs.log(end=op,raw=soak.probe.base64.b64encode(raw).decode(),error=None)
        if op=='S':
            return True
        reply=obs.protocol.decode(raw,token,obs.key)
        obs.ring.accept(op,reply)
        return reply

    def settimeout(self, timeout):
        self.assertEqual(timeout,12)

    def recvfrom(self, size):
        self.assertEqual(size,117)
        if self.last in self.loss or self.fault=='missing':
            raise TimeoutError
        self.advance(4)
        raw=(b'BV2ARMED'+self.route[8:]+(21668500).to_bytes(8,'big')+
             (4322).to_bytes(4,'big')+(21665000).to_bytes(8,'big'))
        signature=hmac.digest(self.key,raw,'sha256')
        return raw+(signature if self.fault!='bad-tag' else bytes(32)),('model',0)

    def run_case(self):
        file=self.folder/'fixture'
        file.write_bytes(self.key)
        value=dict(study=early.SERVER5_STUDY,variant='BV21',duration=DURATION,wifi_key=lean.pin(file),
                   network=dict(host_ip='usb',device_ip='guest'),
                   lan_plan=dict(interface='lan',ifindex=2,host=str(ipaddress.IPv4Interface(1))))
        window=dict(study=value['study'],duration=DURATION,host_boot='model',from_ns=0,end_ns=23000*NS)
        bound=dict(window,end_ns=240*NS)
        boot=str(uuid.UUID(bytes=self.boot))
        self.record('route-consumed',raw=(self.route+hmac.digest(self.key,self.route,'sha256')).hex(),
                    boot=boot,owner=bound,virtual=False,at=0,source='model')
        witness=dict(boot=boot,send_accepted=True,virtual=False,events=[dict(ms=50000)]*27,
                     consumed=self.record('consumed',boot=boot,owner=bound,at=1),
                     finished=self.record('finished',at=2),packet_received=self.record('received',source='model'))
        def exchange(obs,op,due):
            return self.exchange(obs,op,due)
        with patch.object(soak.probe.Probe,'exchange',exchange):
            soak.collect_bound(value,self.folder,lambda: None,dict(interface='usb',ifindex=1),
                               witness,bound,window,self)
        return soak.proof_bound(value,self.folder,witness,bound,window)['report']

    def test_clean(self):
        report=self.run_case()
        self.assertEqual((report['verdict'],report['samples'],report['degraded']),('AWAITING_DOWNLOAD',721,False))
        self.assertEqual(report['counts'],dict(A=1,H=361,S=361,U=73,W=0))
        self.assertTrue(report['shutdown']['armed'])

    def test_hour_offline(self):
        self.loss=range(7200,10800)
        report=self.run_case()
        self.assertEqual((report['verdict'],report['samples'],report['degraded']),('AWAITING_DOWNLOAD',721,True))
        self.assertTrue(all(self.bus[t]==1 for t in self.loss[::60]))
        self.assertEqual(report['counts']['W'],0)

    def test_final_wifi_loss(self):
        self.loss=range(18000,21601)
        r=self.run_case()
        self.assertEqual((r['verdict'],r['samples'],r['degraded']),('NO_PROOF_6H',721,True))
        self.assertNotIn('shutdown',r)

    def test_usb_lost(self):
        self.fault='usb'
        r=self.run_case()
        self.assertEqual((r['end'],r['verdict']),(10800,'USB_LOSS_WIFI_ALIVE'))

    def test_battery_exit(self):
        self.fault='battery'
        r=self.run_case()
        self.assertEqual((r['end'],r['verdict']),(10800,'BOTH_LOST'))
        self.assertNotIn('shutdown',r)

    def test_guest_reset(self):
        self.fault='reset'
        with self.assertRaisesRegex(ValueError,'unbound soak observation'):
            self.run_case()

    def test_forged_low_row(self):
        self.fault='false-floor'
        with self.assertRaisesRegex(ValueError,'negative or incomplete'):
            self.run_case()

    def test_wrong_tag(self):
        self.fault='bad-tag'
        with self.assertRaisesRegex(ValueError,'shutdown proof'):
            self.run_case()

    def test_wlan_disappears_or_changes_index(self):
        routes=(('usb',1,'local','device'),('lan',2,'local','device'))
        obs=soak.Observer(self.folder,self.session,Mock(),routes,self.boot,DURATION)
        obs.server5=True
        stream=Mock()
        with patch.object(soak.socket,'socket') as factory, \
             patch.object(soak.socket,'if_nametoindex',side_effect=[OSError(),3,1,4]):
            factory.return_value.__enter__.return_value=stream
            self.assertIsNone(obs.exchange('H',60))
            self.assertIsNone(obs.exchange('S',60))
            stream.connect.assert_not_called()
            obs.connect(stream,0)
            stream.connect.assert_called_once_with(('device',8080))
            with self.assertRaisesRegex(ValueError,'changed soak interface'):
                obs.connect(stream,0)

    def test_study_lifetime(self):
        for duration in (1800,21600.,True,43200):
            with self.assertRaises(ValueError):
                early.server5(dict(study=early.SERVER5_STUDY,variant='BV21',duration=duration))


class Recovery(unittest.TestCase):
    def setUp(self):
        # Reuse the real synthetic target, lease, owner and restore fixtures.
        self.lab=old.LeanTests()
        self.addCleanup(self.lab.doCleanups)
        self.lab.setUp()
        self.lab.station_fixture(DURATION,early.SERVER5_STUDY)
        link.pin.side_effect=lambda p, **kw: lean.pin(p, **kw) if p.is_relative_to(self.lab.root) else self.lab.original

    def complete(self,degraded):
        at=lean.clock()
        def pending(adapter, request, value, folder, guard, bound, *, window):
            (folder/'station').mkdir()
            note=lean.publish(folder/'station/shutdown.json',dict(at=at))
            return dict(report=dict(verdict='AWAITING_DOWNLOAD',degraded=degraded,shutdown=dict(
                shutdown=note,received_ns=at,download_before_ns=at+12*NS)))
        def snapshot(*args):
            return dict(self.lab.snapshot(),boottime_ns=at+6*NS)
        with patch.object(old.io,'usb_snapshot',side_effect=snapshot), patch.object(early,'collect_bound',pending):
            result=self.lab.trial()
        record=lean.read(self.lab.root/result['evidence']/'result.json')
        self.assertEqual(result['station'],record['station'])
        self.assertEqual(record['degraded'],degraded)
        return record

    def test_clean_closure(self):
        self.assertEqual(self.complete(False)['station'],'HEALTHY_6H')

    def test_degraded_closure(self):
        self.assertEqual(self.complete(True)['station'],'DEGRADED_6H')

    def test_final_health_required(self):
        self.lab.fail='same-boot'
        self.assertEqual(self.complete(False)['station'],'NO_PROOF_6H')

    def test_observer_exception_keeps_normal_restore(self):
        with patch.object(early,'collect_bound',side_effect=RuntimeError('observer')):
            result=self.lab.trial()
        self.assertEqual(result['station'],'NO_PROOF_6H')
        self.assertEqual(result['status'],'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.lab.calls,['download','candidate','restore'])

    def test_restart_hour_three(self):
        def interrupted(adapter,request,value,folder,guard,bound,*,window):
            guard()
            self.lab.now.return_value+=10800
            (folder/'station').mkdir()
            lean.publish(folder/'station/partial.json', dict(owner=window,second=10800))
            raise old.ProcessDeath
        with patch.object(early,'collect_bound',interrupted), self.assertRaises(old.ProcessDeath):
            self.lab.trial()
        self.lab.session.side_effect=AssertionError('recovery cannot depend on a new grant')
        self.lab.home.return_value=False
        self.lab.task_path.unlink()
        Path(self.lab.task['station']['path']).unlink()
        with patch.object(lean,'clock',return_value=2*NS), patch.object(link,'host_boot',return_value='restarted'):
            result=lean.recover()
        self.assertTrue(result['restored'])
        self.assertEqual(result['status'],'ANDROID_CLOSED_HEALTHY')
        self.assertEqual(self.lab.calls,['download','candidate','restore'])
        self.assertNotIn('station',result)
        with self.assertRaises(FileNotFoundError):
            lean.recover()

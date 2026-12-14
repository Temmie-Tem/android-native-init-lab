"""Offline-only controls and trace corruption cases for the bounded long profile."""
import hashlib
import base64
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import s22plus_autonomous_cycle_v1 as cycle
from mainline.s22plus_wdt_h0 import watchdog_owner as owner
from mainline.s22plus_wdt_h0.session import sustain as mod
from s22plus_native_records_v3 import SessionError


class LongControls(unittest.TestCase):
    def test_exact_member_group(self):
        raw={key:key.encode() for key in cycle.SUSTAIN_MEMBERS}
        digests={n:hashlib.sha256(data).hexdigest() for n,data in raw.items()}
        raw['init']=b'fixture'
        with patch.object(cycle,'SUSTAIN_MEMBERS',digests),patch.object(cycle,'SUSTAIN_INIT',
                {hashlib.sha256(raw['init']).hexdigest():180}):
            entries=[dict(name=k,data=v,mode=0o100500,origin='initramfs') for k,v in raw.items()]
            entries.extend(dict(name=k,data=b'',mode=0o40755,origin='initramfs') for k in ('network','pc-power'))
            self.assertEqual(cycle.sustained_profile(entries),180)
            for n,row in enumerate(entries):
                self.assertEqual(cycle.sustained_profile(entries[:n]+entries[n+1:]),0)
                self.assertEqual(cycle.sustained_profile(entries+[row]),0)
                self.assertEqual(cycle.sustained_profile(entries+[dict(row,name='./'+row['name'],mode=0o120777)]),0)
                self.assertEqual(cycle.sustained_profile(entries[:n]+[dict(row,mode=0o120777)]+entries[n+1:]),0)

    def test_legacy_requires_complete_regular_file(self):
        h=hashlib.sha256(b'pinned').hexdigest()
        ids={('g0q_ml030',h):['member']}
        with patch.object(cycle,'UFS_ADMISSION_SHA256',{h}):
            for data in (b'pinned',b'notpinned',b'pinned\0'):
                entries=[dict(name='member',data=data,mode=0o100400)]
                self.assertEqual(cycle.admission_consistent(ids,None,entries),data==b'pinned')

    def test_mixed_and_nested(self):
        ufs='g0q_ml030.ko'
        meter='pc-power/pc_service_power.ko'
        pair={('g0q_ml030',owner.LONG_UFS):[ufs],('pc_service_power',owner.LONG_METER):[meter]}
        self.assertTrue(cycle.admission_consistent(pair,180,[]))
        self.assertFalse(cycle.admission_consistent(pair,None,[]))
        for name in pair:
            for paths in (['sub/foreign'],[pair[name][0]]*2,[]):
                self.assertFalse(cycle.admission_consistent({**pair,name:paths},610,[]))
        self.assertFalse(cycle.admission_consistent({**pair,('g0q_ml030','other'):[ufs]},610,[]))

    def test_lease_floor_no_renewal(self):
        text=Path(mod.__file__).with_name('sustain-dhcp.sh').read_text()
        # No interface commands. Stop before even validating the peer.
        pre=text[:text.index('/run/net/check_lease')]+'exit 0\n'
        env=dict(interface='wlan0',ip='192.0.2.2',subnet='255.255.255.0',router='192.0.2.1')
        for command in ['renew','bound']:
            for lease in ('','+825','0825','0','824','825','900','4294967295','4294967296','1e9'):
                result=subprocess.run(['/bin/sh','-c',pre,'lease',command],env=dict(env,lease=lease))
                self.assertEqual(result.returncode==0,command=='bound' and lease in ('825','900','4294967295'))

    def test_no_implicit_or_wrong_profile(self):
        init=next(d for d,v in cycle.SUSTAIN_INIT.items() if v==610)
        src={k:dict(sha256=v) for k,v in cycle.SUSTAIN_MEMBERS.items()}
        src['init']=dict(sha256=init)
        info=dict(runtime_sources=src,performance='current',idle_mode='deep',variant='SESSION')
        for bad in (None,'610',True,600,180,360,611):
            with self.assertRaises(SessionError):
                owner._lan_profile(info if bad is None else dict(info,lan_seconds=bad))
        self.assertEqual(owner._lan_profile(dict(info,lan_seconds=610)),610)
        self.assertIsNone(owner._lan_profile({}))

    def test_cadence_has_no_deadline_extension_or_catchup(self):
        from unittest.mock import Mock
        event = Mock()
        event.wait.return_value = False
        guard = Mock()
        now = 60 * mod.NS
        earliest = now + mod.NS // 4
        with patch.object(owner, 'clock', side_effect=[now, earliest]):
            self.assertTrue(owner._web_slot(earliest, now+3*mod.NS, event, guard))
        event.wait.assert_called_once_with(.25)
        self.assertEqual(guard.call_count, 2)
        event.wait.reset_mock()
        with patch.object(owner, 'clock', return_value=now):
            self.assertFalse(owner._web_slot(earliest, earliest+2*mod.NS, event, guard))
            self.assertTrue(owner._web_slot(now-1, now+3*mod.NS, event, guard))
        event.wait.assert_not_called()
        with patch.object(owner, 'clock', side_effect=[now, now+mod.NS]):
            self.assertFalse(owner._web_slot(earliest, now+3*mod.NS, event, guard))
        with patch.object(owner, 'clock', return_value=now):
            with self.assertRaises(SessionError):
                owner._web_slot(earliest, now+3*mod.NS, event, guard)
            event.wait.return_value = True
            with self.assertRaises(SessionError):
                owner._web_slot(earliest, now+3*mod.NS, event, guard)
            event.wait.return_value = False
            with self.assertRaises(SessionError):
                owner._web_slot(earliest, now+3*mod.NS, event,
                                Mock(side_effect=[None, SessionError('expired')]))

    def test_raw_period_is_validated_without_relabeling_old_results(self):
        period = mod.NS // 4
        r = dict(min_period_ns=period)
        values = [(0,), (period,), (2*period+1,)]
        self.assertIsNone(mod._period({}, {}, 360, values))
        for seconds in (360, 610):
            self.assertEqual(mod._period(r, r, seconds, values), period)
            for bad in ({}, dict(min_period_ns=0), dict(min_period_ns=float(period))):
                with self.assertRaises(ValueError):
                    mod._period(r, bad, seconds, values)
            with self.assertRaises(ValueError):
                mod._period(r, r, seconds, [(0,), (period-1,)])

    def test_prefix_response_is_unambiguous(self):
        line = b'HTTP/1.0 206 Partial Content\r\n'
        span = b'Content-Range: bytes 0-65535/1048576'
        length = b'Content-Length: 65536'
        raw = line + span + b'\r\n' + length
        self.assertTrue(owner._prefix_headers(raw))
        self.assertTrue(owner._prefix_headers(bytearray(raw)))
        self.assertTrue(owner._prefix_headers(raw.replace(b'1.0', b'1.1').replace(span, span.lower())))
        for bad in [raw.replace(b'206', b'200'), raw.replace(b'65535', b'65536'), raw.replace(b'1048576', b'*'),
                    raw.replace(length, b''), raw.replace(span, b''), raw+b'\r\n'+span, raw+b'\r\n'+length,
                    raw+b'\r\n Content-Range: bad', raw+b'\r\nTransfer-Encoding: chunked',
                    raw+b'\r\nContent-Encoding: gzip']:
            self.assertFalse(owner._prefix_headers(bad))

    def test_fixed_prefix_fragmented_receive_and_digest(self):
        from unittest.mock import MagicMock
        peer, local = '192.0.2.2', '192.0.2.1'
        payload = b'0'*36+b'\n'+b'Z'*(65536-37)
        header = (b'HTTP/1.1 206 Partial Content\r\nContent-Length: 65536\r\n'
                  b'Content-Range: bytes 0-65535/1048576\r\n\r\n')
        expected = hashlib.sha256(payload).digest()
        for data, ok in [(header+payload, True), (header+payload[:-1], False),
                         (header+payload+b'X', False), (header+b'1'+payload[1:], False),
                         (header.replace(b'206', b'200')+payload, False)]:
            sock = MagicMock()
            tcp = sock.__enter__.return_value
            tcp.getpeername.return_value = (peer, 8080)
            tcp.getsockname.return_value = (local, 65500)
            tcp.getsockopt.side_effect = [b'test0\x00', 1]
            tcp.recv.side_effect = [data[:15], data[15:117], data[117:], b'']
            with patch.object(owner.socket, 'socket', return_value=sock), \
                    patch.object(owner.socket, 'if_nametoindex', return_value=3):
                def get():
                    return owner._fixed_web(peer, local, 'test0', 3, expected, lambda: None, prefix=True)
                if ok:
                    self.assertEqual(owner.LAN_ROW.unpack(get())[-1], expected)
                else:
                    with self.assertRaises(SessionError):
                        get()
            tcp.connect.assert_called_once_with((peer, 8080))
            tcp.sendall.assert_called_once_with(b'GET /sustain.bin HTTP/1.1\r\nHost: 192.0.2.2\r\n'
                                                b'Range: bytes=0-65535\r\nConnection: close\r\n\r\n')

    def test_prefix_ledger_binding(self):
        req = dict(response_bytes=65536, min_period_ns=250000000)
        self.assertEqual(mod._body_bytes({}, {}, 360), 1048576)
        for duration in (360, 610):
            self.assertEqual(mod._body_bytes(req, req, duration), owner.LAN_PREFIX)
            for bad in [dict(response_bytes=65536), {}, dict(req, response_bytes=65536.0),
                        dict(req, response_bytes=1048576)]:
                with self.assertRaises(ValueError):
                    mod._body_bytes(req, bad, duration)
        with self.assertRaises(ValueError):
            mod._body_bytes(req, req, 180)

    def test_no_get_after_expiry(self):
        from unittest.mock import MagicMock
        sock=MagicMock()
        def refused():
            raise SessionError('expired')
        with patch.object(owner.socket,'socket',return_value=sock):
            with self.assertRaises(SessionError):
                owner._fixed_web('192.0.2.2','192.0.2.1','test0',1,b'',refused)
        sock.__enter__().connect.assert_not_called()
        sock.__enter__().sendall.assert_not_called()

    def test_trace_layout_and_faults(self):
        self.assertEqual((mod.HEAD.size,mod.METER.size,mod.ROW.size),(140,16,28))
        for index,(case,sec) in enumerate(mod.DURATIONS.items()):
            start=86000
            n=sec//10+1
            sweeps=(sec+6)*5+1
            ticks=sec//5+18
            p=bytearray(2052)
            fields=[start,0,start+sec*1000,70000,*([sec*1000-200]*4),0,0,0,0,
                    8+index,0,17,sweeps,209,n,15,1+sec//60,*([4000,18000,4000,18000]*3),
                    *([440]*17),*([0]*6),12,0,sec]
            mod.HEAD.pack_into(p,0,*fields)
            adc,t=next((adc,t) for adc,t in mod.calibration().items() if 240<=t<=280)
            for j in range(1+sec//60):
                ms=76000+j*60000
                mod.METER.pack_into(p,140+j*16,ms,ms+2,adc,t)
            for j in range(n):
                mod.ROW.pack_into(p,316+j*28,start+j*10000,j*80000,440,*([15000,14000,18000]*3))
            def run():
                return mod.measurement(b'I1 1 L1 '+base64.b64encode(p)+b'\n',case,ticks)
            self.assertEqual(run()['elapsed_s'],sec)
            for field,bad in ((0,5000),(2,880000),(13,60),(15,sweeps-1),(16,750),(17,n-1),(18,255),
                              (19,1),(32,700),(55,0),(57,sec-1)):
                values=fields.copy()
                values[field]=bad
                mod.HEAD.pack_into(p,0,*values)
                if field==13:
                    self.assertEqual(run()['status'],'STOPPED')
                else:
                    with self.assertRaises(ValueError,msg=str(field)):
                        run()

    def test_panel_incomplete_cannot_continue(self):
        with patch.object(owner,'pin',return_value={'sha256':'0'*64}):
            self.assertFalse(owner._panel_completed(Path('/unread')))
        with patch.object(owner,'read',return_value=dict(raw='00')):
            self.assertFalse(owner._panel_completed(Path('/unread')))
        with patch.object(owner,'read',return_value=dict(raw=b'LOAD-ERROR -1\n'.hex())):
            self.assertFalse(owner._panel_completed(Path('/unread')))

    def test_wrong_sustained_seal(self):
        import json, tempfile
        raw={k:k.encode() for k in ('init','initramfs','kernel','dtb')}
        inspected=dict(entries=[],blobs=raw,binding=[],payload=[])
        runtime={k:dict(sha256=hashlib.sha256(v).hexdigest()) for k,v in raw.items()}
        runtime.update({k:dict(sha256=v) for k,v in cycle.SUSTAIN_MEMBERS.items()})
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()
            f=root/'delivery.json'
            info=dict(ap=dict(sha256='a'*64),runtime_sources=runtime,lan_seconds=610,variant='SESSION')
            c=cycle.Cycle(root)
            def check():
                f.write_text(json.dumps(info))
                return c._seal_binding(dict(_seal_result=f,ap_sha256='a'*64))['result']
            with patch.object(c,'inspect',return_value=inspected),patch.object(cycle,'sustained_profile',return_value=610):
                self.assertEqual(check(),'PASS')
                info['lan_seconds']=180
                self.assertEqual(check(),'FAIL')
                info['lan_seconds']=610
                for key in ('init','initramfs','transport'):
                    with patch.dict(runtime,{key:dict(sha256='b'*64)}):
                        self.assertEqual(check(),'FAIL')

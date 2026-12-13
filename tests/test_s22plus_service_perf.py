"""Negative controls for the guarded, read-only service comparison."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from mainline.s22plus_wdt_h0 import watchdog_owner as wo
from mainline.s22plus_wdt_h0.session import idle_report as report
from s22plus_native_records_v3 import read
from test_s22plus_session_idle import frame, Stream


def packet(mode=2,changes=None):
    values=[mode,3,1, 0,7,7,0,3,3,0]
    values+=2*[mode,7,5 if mode else 7,2 if mode else 0,3,1 if mode==2 else 3,2 if mode==2 else 0]
    for i in range(5):
        values.extend([83000+10000*i,10000000,5000000,4000000,20000000,4114340655706921973,0])
    for k,v in (changes or {}).items():
        values[k]=v
    return frame().rstrip()+b' P1 '+b' '.join(str(n).encode() for n in values)+b'\n'


class Results(unittest.TestCase):
    def setUp(self):
        p=mock.patch.object(report,'calibration',return_value={25762:245})
        p.start()
        self.addCleanup(p.stop)

    def test_three_fixed_modes(self):
        for n,profile in enumerate(('current','clocks','domains')):
            d=report.decode_performance(packet(n),profile,31)
            self.assertEqual(len(d['rows']),5)
            self.assertEqual(d['masks'][2]['level'],n)
            self.assertEqual(d['idle']['witness_flags'],7)

    def test_partial_is_not_a_result(self):
        for change in ({1:1},{2:0},{1:4}):
            d=report.decode_performance(packet(changes=change),'domains',31)
            self.assertEqual(d['status'],'UNAVAILABLE')
        with self.assertRaises(ValueError):
            report.decode_performance(packet(),'current',31)

    def test_frame_phase_cadence_and_checksums(self):
        for change in ({3:2},{6:1},{9:1},{10:1},{11:0},{19:8},{20:1},{24:60001},{31:83300},
                       {25:0},{26:0},{27:0},{28:0},{29:0},{30:1},{58:-1}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                report.decode_performance(packet(changes=change),'domains',31)

    def test_unavailable_direct_io_is_not_throughput(self):
        r=report.decode_performance(packet(changes={28:0,30:22}),'domains',31)
        self.assertEqual(r['rows'][0]['read_errno'],22)

    def test_no_mode_on_other_carriers(self):
        self.assertIsNone(wo._performance({}))
        for v in ({'performance':'other'}, {'performance':'clocks','idle_mode':'wfi'},
                  {'performance':'domains','variant':'W3'}):
            with self.assertRaises(ValueError):wo._performance(v)


class Wire(unittest.TestCase):
    def test_marker_is_single_bound_and_opt_in(self):
        ctx=b'P'*32
        class WireStream(Stream):
            def sendall(self,buf):
                pass
        for feature,marker in [(True,b'X'*32),(False,ctx),(True,ctx)]:
            with tempfile.TemporaryDirectory() as d, mock.patch.object(wo,'service_end',return_value=2**63-1), \
                 mock.patch.object(wo,'_service_probe') as probe:
                stream=WireStream(b''.join(b'W12STEP1'+ctx+bytes([i]) for i in range(2))+
                    b'W12PERF1'+marker+b'W12PERF1'+marker)
                meta=dict(end_ns=2**63-1,idle_mode='deep')
                if feature:meta['performance']='domains'
                with self.assertRaises(ValueError):
                    wo._session_steps(stream,Path(d),meta,ctx,lambda end:True,lambda *args:None)
                probe.assert_not_called()

    def test_stopped_never_connects(self):
        with tempfile.TemporaryDirectory() as d, mock.patch('s22plus_installed_lan_observation_v1.bound_tcp') as tcp:
            wo._service_probe(Path(d),{},b'A'*32,12,wo.clock()+10**9,lambda end:False)
            self.assertEqual(read(Path(d)/'perf-ssh-12/result.json')['status'],'UNAVAILABLE')
            tcp.assert_not_called()

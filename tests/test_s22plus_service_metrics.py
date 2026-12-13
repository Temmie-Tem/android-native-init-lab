import copy
import unittest

from mainline.s22plus_wdt_h0.session import service_metrics as metrics


class ServiceMetrics(unittest.TestCase):
    def fixture(self, case='service52'):
        duration = 48 if case == 'service48' else 52
        rows = [dict(elapsed_ms=i*2000, chunks=[100,0,0], peak_deci_c=400+i,
                     khz=[[0,0,120]]*3) for i in range(duration//2+3)]
        for i in [0,1,-1]:
            rows[i]['chunks'] = [9999,0,0]
        cpu = dict(case=case, status='MEASURED', samples=rows,
                   limits_khz=[[0,0,0,120]]*3, sensor_peaks_deci_c=[440], irq_delta=[],
                   busy_ms=[], max_gap_ms=202, http_us=list(range(10,790,10)))
        service = dict(owner='fixture', closure_digest='a'*64, terminal='ANDROID_CLOSED_HEALTHY',
                       performance=dict(cpu=cpu))
        bench = dict(cpu=copy.deepcopy(cpu), profile=case, rows=[dict(ssh_ms=i,tcp_ms=1)
                     for i in (1,2,3,4,9)], temperature_C=[25,26])
        return service,bench

    def test_sample_alignment(self):
        for case in ['service48','service52','little52']:
            s,b = self.fixture(case)
            result = metrics.reduce_run(s,b)
            self.assertEqual(result['work_mps'],6.554)
            self.assertEqual(result['drift_pct'],0)
            self.assertEqual(result['last16_c_per_10s'],.5)
            self.assertEqual(result['http_active_us']['min'],120)
            self.assertEqual(result['http_active_us']['max'],590 if case=='service48' else 630)
            self.assertEqual(result['http_active_us']['n'],result['elapsed_s'])
            self.assertEqual(result['ssh_ms']['p95'],9)

    def test_missing_and_stopped(self):
        s,b = self.fixture()
        b['cpu']['http_us'].pop()
        with self.assertRaises(ValueError):
            metrics.reduce_run(s,b)
        s,b = self.fixture()
        b['rows'][0]['ssh_ms']=None
        with self.assertRaises(ValueError):
            metrics.reduce_run(s,b)
        s,b = self.fixture()
        s['performance']['cpu']['status']=b['cpu']['status']='STOPPED'
        with self.assertRaises(ValueError):
            metrics.reduce_run(s,b)

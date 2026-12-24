"""Small, identifier-free replay cases. Run with unittest discovery in this directory."""
import unittest

from client import distribution, parse, sources
from cell import reduce_rows


class Meter(unittest.TestCase):
    def test_irq(self):
        # Interrupt-controller numbers must not be included. Sparse CPU masks are possible.
        self.assertEqual(sources([' CPU0 CPU7', '11: 1917 1915 GICv3 27 Level arch_timer',
                                  'IPI1: 144 103 Function call interrupts','Err: 0']),
                         {'11 GICv3 27 Level arch_timer':3832,'IPI1 Function call interrupts':247})

    def test_cache(self):
        raw = """@hello y2q 7.2.11 1000 100
@begin 1000000000
@file /proc/stat
:cpu0 1 0 1 10
:ctxt 30
@file /sys/devices/system/cpu/cpu0/cpuidle/state1/time
:10
@file /sys/class/wakeup/wakeup2/name
:charger
@file /sys/class/wakeup/wakeup2/event_count
:13
@sample 1000000000
@file /sys/kernel/y2q_status
:sample=5 now_s=1 sampled_s=1
:gauge_read=1 soc256=25603 uv=4316718 ua=-1875 input_uA=308250
:y2q-tsens0-01 mC=39300
:y2q-tsens0-02 mC=40000
@sample 2000000000
@file /sys/kernel/y2q_status
:sample=5 now_s=2 sampled_s=1
:gauge_read=1 soc256=25603 uv=4316718 ua=-1875 input_uA=308250
@sample 3000000000
@file /sys/kernel/y2q_status
:sample=6 now_s=3 sampled_s=3
:gauge_read=1 soc256=25603 uv=4316718 ua=0 input_uA=unknown
@file /sys/kernel/y2q_panel
:adc_valid=0 battery_mC=-2147483648
@end 3000000000
@file /proc/stat
:cpu0 2 0 1 160
:ctxt 29
@file /sys/devices/system/cpu/cpu0/cpuidle/state1/time
:1500010
@file /sys/class/wakeup/wakeup2/name
:charger
@file /sys/class/wakeup/wakeup2/event_count
:20
@file /proc/diskstats
@error 2
@done
"""
        r = parse(raw)
        self.assertEqual(r['y2q_samples'],2)
        self.assertEqual(r['windows'][0]['y2q_input_uA']['n'],1)
        self.assertEqual(r['y2q_cooling']['peak_mC']['max'],40000)
        self.assertEqual(r['y2q_cache']['soc256']['max'],25603)
        self.assertEqual(r['y2q_input_unknown'],1)
        self.assertEqual(r['y2q_cache']['input_uA']['mean'],308250)
        self.assertLess(r['y2q_net_into_cell_mW']['mean'],0)
        self.assertIsNone(r['y2q_panel']['battery_mC'])
        self.assertEqual(r['per_second']['wakeup/wakeup2 charger/event_count'],3.5)
        self.assertEqual(r['missing']['/proc/diskstats'],'errno=2')
        self.assertIn('ctxt',r['missing'])
        self.assertEqual(r['cpu_idle_percent']['cpu0/idle_ticks'],75)
        self.assertEqual(r['idle_state_percent']['cpu0/cpuidle/state1/time'],75)
        with self.assertRaisesRegex(ValueError,'check=frame value=.*limit='):
            parse(raw.replace('@done',''))

    def test_minutes(self):
        raw = """@hello g0q 7.3.11 1000 100
@begin 60500000000
@sample 61000000000
@file /server4-health
:S4_PROBE end_ms=61000 work_ms=245
@sample 62000000000
@file /server4-health
:S4_PROBE end_ms=61000 work_ms=245
@end 121000000000
@file /server5-health
:S5 minute=0 uptime_s=60 current_ua=781 probe_max_ms=600
:S5 minute=1 uptime_s=120 current_ua=-781 probe_max_ms=278
@done
"""
        r = parse(raw)
        self.assertEqual(r['probe_work_ms']['n'],1)
        self.assertEqual(r['g0q_minutes']['probe_max_ms']['max'],278)
        self.assertEqual(r['g0q_minutes']['current_ua']['mean'],-781)
        self.assertIsNone(r['y2q_net_into_cell_mW'])

    def test_quantiles_and_energy(self):
        self.assertEqual(distribution(range(100))['p99'],98)
        self.assertIsNone(distribution([]))
        rows = [dict(current=i,voltage_uv=4000000,gauge_ms=t)
                for t,i in [(0,-100000),(30000,0),(60000,50000)]]
        r = reduce_rows(rows)
        self.assertEqual(r['time_weighted_mW'],-50)
        self.assertAlmostEqual(r['estimated_net_mWh'],-5/6,places=3)

    def test_block_rates(self):
        raw = """@hello g0q 7.3.11 1000 100
@begin 1000000000
@file /proc/diskstats
:8 0 sda 1 0 0 2 0 0 0 0 0 0 0
@end 3000000000
@file /proc/diskstats
:8 0 sda 5 0 4096 18 0 0 0 0 0 10 16
:8 1 sda1 5 0 4096 18 0 0 0 0 0 10 16
@done
"""
        self.assertEqual(parse(raw)['block'],{'sda':dict(mean_read_ms=4,mean_queue_depth=.008,read_MiB_s=1)})


if __name__=='__main__':
    unittest.main()

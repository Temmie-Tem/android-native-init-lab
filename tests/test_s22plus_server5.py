"""Pure H0 tests for the diskless server. No network, devices or private files."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

BASE=Path(__file__).resolve().parents[1]/'workspace/public/src/platform/base_v2/resident_ram'
sys.path.insert(0,str(BASE))
import server5_pc
import server5_keys as keys
from server5_history import rows, hourly
from server5_pc import schedule


class Enrollment(unittest.TestCase):
    def setUp(self):
        pub=Ed25519PrivateKey.generate().public_key()
        self.key=pub.public_bytes(Encoding.OpenSSH,PublicFormat.OpenSSH)

    def test_public_only(self):
        self.assertEqual(keys.parse(b''),b'')
        self.assertTrue(keys.parse(self.key+b' comment\n')==self.key+b'\n')
        for line in (b'option '+self.key,self.key+b'\n'+self.key,b'unknown x',self.key[:-2],
                     self.key+b'\0',b'not a public key',self.key+b'\ninvalid'):
            with self.assertRaises(ValueError):
                keys.parse(line)

    def test_requires_current_pc_challenge(self):
        cmd=keys.enroll(bytes(32),bytes(32),'add',self.key+b'\n')
        with mock.patch.object(sys,'stdin',mock.Mock(buffer=io.BytesIO(cmd))), \
             mock.patch.object(sys,'stdout',io.StringIO()), \
             mock.patch.object(keys.os,'urandom',return_value=b'x'*32), \
             mock.patch.object(Path,'read_bytes',return_value=bytes(32)), \
             self.assertRaises(ValueError):
            keys.serve()


class Retention(unittest.TestCase):
    def test_cadence(self):
        self.assertEqual(schedule(21600,0),list(range(1740,21600,1800)))
        self.assertEqual(schedule(21600,21000),[21540])
        self.assertEqual(schedule(3600,3540),[])

    def test_scheduled_pulls_recheck_boot(self):
        uptime=b'64.0 0.0\n'
        minute=b'S5 minute=0 uptime_s=64 remaining_s=21600'.ljust(447)+b'\n'
        proof=mock.Mock()
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(server5_pc.sp,'check_output',
                               side_effect=[b'ready\n',b'',uptime+minute]+[b'tar']*13), \
             mock.patch.object(server5_pc.pc,'inspect') as inspect, \
             mock.patch.object(server5_pc.time,'sleep') as sleep, \
             mock.patch.object(server5_pc.time,'monotonic',return_value=0), \
             mock.patch.object(sys,'stdout',io.StringIO()):
            server5_pc.watch(['model'],Path(tmp),21600,False,proof)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],schedule(21600,0))
            self.assertEqual(proof.call_count,12)
            self.assertEqual(inspect.call_count,13)
            self.assertEqual(len(list(Path(tmp).glob('*.tar'))),13)

    def test_six_hour_ring(self):
        slots=bytearray(361*448)
        for i in range(362):
            n=(i%361)*448
            line=(f'S5 minute={i} probe_max_ms={i} cpu_max_mc=41000 battery_mc=28000 '
                  'llcc_peak=12 ddr_peak=22 growth_warn=0 rx=2 tx=3 renew=1 reconnects=1 drops=1 '
                  'soc=70 free_kib=1000000 available_kib=2000000')
            slots[n:n+448]=line.encode().ljust(447)+b'\n'
        self.assertEqual([r['minute'] for r in rows(slots)],list(range(1,362)))
        slots[0]=0
        summary=list(hourly(rows(slots)))
        self.assertEqual([r['probe_max_ms'] for r in summary],list(range(60,361,60)))
        self.assertTrue(all(r['minutes']==60 and r['soc']==70 for r in summary))


if __name__=='__main__':
    unittest.main()

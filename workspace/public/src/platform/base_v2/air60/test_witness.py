import hmac
import os
import unittest
import uuid
from pathlib import Path
import tempfile
import sys

ROOT=Path(__file__).resolve().parents[6]
sys.path[:0]=[str(ROOT),str(ROOT/'workspace/public/src/scripts/revalidation')]
from s22plus_native_records_v3 import pin,verify

from witness import Witness


class Evidence(unittest.TestCase):
    def setUp(self):
        self.boot=str(uuid.uuid4())
        self.key=os.urandom(32)
        self.w=Witness(self.key)
        self.timeline=dict(transfer_ns=0,first_ns=90000000000,finish_ns=3692000000000,
                           download_ns=3696000000000,ssh_boot=self.boot)

    def packet(self,data):
        data=data.encode()
        return data+hmac.digest(self.key,data,'sha256')

    def row(self,i):
        elapsed=i*30000
        return self.packet(f'AIR60ROW {self.boot} {i+1} 69000 {elapsed} {68700+elapsed} '
                           '25603 34400 44400 -42968 4342187 52 64 96 12 5 1 1 8 stop_soc256 25603 20480')

    def finish(self,now=3671000):
        return self.packet(f'AIR60END {self.boot} 121 69000 {now} 3668000 3670000 720')

    def hour(self,omit=None):
        for i in range(121):
            if i!=omit:
                self.assertTrue(self.w.receive(self.row(i)))

    def test_hour(self):
        self.hour()
        self.assertTrue(self.w.receive(self.finish()))
        self.assertEqual(self.w.evidence(**self.timeline)['linked'],121)
        for bad in [dict(download_ns=3704000000000),dict(ssh_boot=str(uuid.uuid4())),
                    dict(first_ns=180000000000),dict(transfer_ns=91000000000)]:
            with self.assertRaises(ValueError):
                self.w.evidence(**(self.timeline|bad))

    def test_proposed_reader(self):
        # Load only the added function. No station import or live runner.
        patch=Path(__file__).with_name('runner-proposal.patch').read_text()
        added=''.join(line[1:] for line in patch.splitlines(True)[3:] if line.startswith('+'))
        scope={'verify':verify}
        exec(compile(added,'reader-proposal','exec'),scope)
        with tempfile.TemporaryDirectory(dir=ROOT/'workspace/private/scratch') as d:
            key=Path(d)/'model'
            key.write_bytes(self.key)
            manifest=dict(study='AIR60-H0',duration=3600,ap=dict(sha256='model'),key=pin(key))
            result=dict(status='ANDROID_CLOSED_HEALTHY',candidate='TRANSFERRED',
                        attendance='attended',ap_sha256='model')
            capture=[((90+30*i)*10**9,'fixture',self.row(i)) for i in range(121)]
            capture.append((3692000000000,'fixture',self.finish()))
            ssh=dict(at=92000000000,host_boot='one',uid=1000,source='fixture',guest_boot=self.boot)
            transfer=dict(topology='lane',boottime_ns=0)
            restore=dict(topology='lane',boottime_ns=3696000000000)
            def classify():
                return scope['air60_trace'](manifest,result,transfer,restore,capture,ssh,'one')
            self.assertTrue(classify()['continuous_observation'])
            for obj,k,v in [(result,'status','RECOVERY_FAILED'),(result,'candidate','UNCERTAIN'),
                            (ssh,'host_boot','two'),(ssh,'uid',0),(ssh,'source','other'),
                            (restore,'topology','different'),(manifest,'duration',1800)]:
                old=obj[k]
                obj[k]=v
                with self.assertRaises(ValueError):
                    classify()
                obj[k]=old

    def test_reset(self):
        self.w.receive(self.row(0))
        self.boot=str(uuid.uuid4())
        with self.assertRaisesRegex(ValueError,'one_boot_epoch'):
            self.w.receive(self.row(1))

    def test_gap(self):
        self.hour(30)
        self.w.receive(self.finish())
        with self.assertRaisesRegex(ValueError,'missing_rows'):
            self.w.evidence(**self.timeline)

    def test_early(self):
        self.hour()
        with self.assertRaisesRegex(ValueError,'finish_ms'):
            self.w.receive(self.finish(3668999))
        with self.assertRaisesRegex(ValueError,'previous_error'):
            self.w.receive(self.finish())

    def test_wrong_key_and_duplicates(self):
        self.assertFalse(Witness(os.urandom(32)).receive(self.row(0)))
        self.w.receive(self.row(0))
        with self.assertRaisesRegex(ValueError,'row_seq'):
            self.w.receive(self.row(0))


if __name__=='__main__':
    unittest.main()

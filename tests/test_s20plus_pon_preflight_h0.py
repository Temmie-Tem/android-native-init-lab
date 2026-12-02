"""The diagnostic query cannot request NOP or qualify a PMIC reset by itself."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1]/'workspace/public/src/mainline/s20plus_y2q_h0'
sys.path.insert(0,str(SRC))
import pon_preflight_wire as wire


class PonObserver(unittest.TestCase):
    def test_mmio(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp)/'pon'
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-I',SRC/'ufs-link',
                            Path(__file__).with_name('s20plus_pon_observer.c'),'-o',binary],check=True)
            for case in ('dvdd','warm','timeout','denied','dropped','failure','changed',
                         'foreign-subtype','wrong-version','bad-count','other-owner','duplicate'):
                subprocess.run([binary,case],check=True,stdout=subprocess.DEVNULL)

    def test_query(self):
        serial = 'y2q-'+'b'*32
        nonce,req = wire.request(serial)
        self.assertEqual(req, b'\nY2QP L '+b'b'*32+b' '+nonce+b'\n')
        prefix=req[:-1].replace(b'Y2QP L',b'Y2QP R')+b' '
        for value in (1,7,8):
            data=prefix+b'pon-v1 00 04 00000000000000000e060'+str(value).encode()+b'80 0100208000\n'
            result=wire.response(data,serial,nonce)
            self.assertEqual(result['both_s2_mode'],value)
            self.assertTrue(result['both_s2_enabled'])
            self.assertFalse(result['power_s2_enabled'] or result['resin_s2_enabled'])
            self.assertNotIn('return_allowed',result)
            for bad in (data[:-1],data+data,data.replace(b'Y2QP',b'Y2Q7'),data.replace(b' 04 ',b' 05 '),
                        data.replace(nonce,b'x'*32)):
                with self.assertRaises(ValueError):
                    wire.response(bad,serial,nonce)
        for rc in (-19,-16,-11,-5):
            self.assertEqual(wire.response(prefix+f'pon-unavailable {rc}\n'.encode(),serial,nonce),
                             {'state':'unavailable','errno':rc})

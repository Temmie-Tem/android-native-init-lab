"""Profile routing only. All connections and SSH commands are test doubles."""
from contextlib import nullcontext
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[3]/'platform/base_v2'
sys.path[:0]=[str(BASE/'resident_ram'),str(BASE/'diskroot')]
import slot_pc
import server5_pc as ram


class Client(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(slot_pc,'session',side_effect=AssertionError('disk profile')))
        self.enterContext(patch.object(slot_pc,'relay',side_effect=AssertionError('disk proxy')))
        self.session=(['ssh'],None,None,None,21600,None)
        self.connect=self.enterContext(patch.object(ram,'connect',return_value=nullcontext(self.session)))

    def test_explicit(self):
        for name in ('server5-73','server5'):
            for link in ('wifi','usb'):
                with patch.object(ram,'watch') as watch:
                    slot_pc.main(['--profile',name,link,'watch'])
                    self.connect.assert_called_with(name,link)
                    watch.assert_called_once_with(['ssh'],None,21600,False,None)

    def test_env_shell(self):
        with patch.dict(slot_pc.os.environ,S22_PROFILE='server5-73'), \
             patch.object(ram.sp,'call',return_value=0) as ssh, self.assertRaises(SystemExit) as end:
            slot_pc.main([])
        self.assertEqual(end.exception.code,0)
        self.connect.assert_called_once_with('server5-73','wifi')
        ssh.assert_called_once_with(['ssh'])

    def test_explicit_precedence(self):
        with patch.dict(slot_pc.os.environ,S22_PROFILE='server6-short'), \
             patch.object(ram.sp,'call',return_value=0) as ssh, self.assertRaises(SystemExit):
            slot_pc.main(['--profile','server5-73','usb','s22-health','hourly'])
        self.connect.assert_called_once_with('server5-73','usb')
        ssh.assert_called_once_with(['ssh','s22-health','hourly'])

    def test_wrong_builder(self):
        with patch.object(ram,'repack') as repack, self.assertRaisesRegex(ValueError,'repack_kernel'):
            slot_pc.main(['--profile','server5-73','repack','server5-test'])
        repack.assert_not_called()
        self.connect.assert_not_called()


if __name__=='__main__':
    unittest.main()

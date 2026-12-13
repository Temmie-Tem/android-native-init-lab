"""Offline panel release ordering, negative paths and evidence validation."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'workspace/public/src'
sys.path.extend([str(SRC/'scripts/revalidation'),str(SRC)])
from mainline.s22plus_wdt_h0 import watchdog_owner as wo
from s22plus_native_records_v3 import SessionError
from mainline.s22plus_wdt_h0.session import panel_power as power

R4 = ROOT/'workspace/private/outputs/s22plus-oled-off-h0-20261207/r4/kernel-result.json'


class PanelPower(unittest.TestCase):
    def test_exact_module_only(self):
        for digest in wo.PANEL_POWER.values():
            value = dict(variant='SESSION',idle_mode='deep',performance='current',
                         runtime_sources={wo.PANEL_MODULE:dict(sha256=digest),'pc-power/pc_service_power.ko':{}})
            self.assertTrue(wo._panel_slot(value))
            self.assertFalse(wo._panel_r4(value))
            for override in [dict(variant='W3'),dict(performance='clocks'),dict(idle_mode='wfi')]:
                with self.assertRaises(SessionError):
                    wo._panel_slot(dict(value,**override))
            value['runtime_sources'][wo.PANEL_MODULE]['sha256']='0'*64
            self.assertFalse(wo._panel_slot(value))

    @unittest.skipUnless(R4.exists(), 'retained panel fixture unavailable')
    def test_proof(self):
        dcs=json.loads(R4.read_bytes())['raw_lines']['live-drain'].encode()
        for profile in power.LEVELS:
            frame=power.fixture(dcs,profile)
            self.assertEqual(power.decode(frame,profile)['status'],'VERIFIED')
            with self.assertRaises(ValueError):
                power.decode(frame,'icc' if profile!='icc' else 'hold')
            for bad in [frame[:-1],frame+b'\n',frame.replace(b'4 4 ',b'3 3 ',1),frame.replace(b' PP1 ',b' PP1  ')]:
                with self.assertRaises(ValueError):
                    power.decode(bad,profile)

    @unittest.skipUnless(R4.exists() and shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-gcc'),
                         'ARM64 model tools or retained panel fixture unavailable')
    def test_aarch64_sequences(self):
        dcs=json.loads(R4.read_bytes())['raw_lines']['live-drain'].encode()
        model=Path(__file__).with_name('s22plus_panel_power_model.c')
        with tempfile.TemporaryDirectory() as tmp:
            for level,profile in enumerate(power.LEVELS):
                exe=Path(tmp)/profile
                subprocess.run(['aarch64-linux-gnu-gcc','-Wall','-Werror','-O2','-static',
                                '-I',Path(power.__file__).parent,'-DPANEL_LEVEL='+str(level),model,'-o',exe],check=True)
                self.assertIn('ARM aarch64',subprocess.check_output(['file',exe],text=True))
                lines=subprocess.check_output(['qemu-aarch64',exe],timeout=10).splitlines(keepends=True)
                self.assertEqual(len(lines),16)
                for case,tail in enumerate(lines):
                    frame=dcs[:-1]+tail
                    if case==0:
                        self.assertEqual(frame,power.fixture(dcs,profile))
                    expected=case==0 or (case in (10,11) and level==0) or (case in (12,13) and level<2)
                    self.assertEqual(power.decode(frame,profile)['status']=='VERIFIED',expected,(profile,case))

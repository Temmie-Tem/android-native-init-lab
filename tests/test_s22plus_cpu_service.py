"""CPU service trace and process-independent expiry tests."""
from pathlib import Path
import base64
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
from mainline.s22plus_wdt_h0.session import cpu_report as cpu


def packet(mode=0, **kwargs):
    data=bytearray(944)
    header=[78000,mode,0,17,271,220,0,27,255 if mode in (2,4) else 15 if mode==3 else 0]
    for field,index in (('error',2),('gap',5),('zones',3),('mask',8)):
        if field in kwargs:header[index]=kwargs[field]
    cpu.HEAD.pack_into(data,0,*header,*([4000,20000,4000,20000]*3),*([410]*17),
                       *[47500 if header[8]&(1<<j) else 0 for j in range(8)],0,0,0,0,1,0)
    for i in range(27):
        n=1000 if 1<i<26 and mode>=2 else 0
        others=n if mode in (2,4) else 0
        cpu.ROW.pack_into(data,106+28*i,54000 if i==26 else 2000*i,410,*([10000,10000,20000]*3),n,others,others)
    for i in range(5):
        cpu.PROBE.pack_into(data,864+i*16,17000000,*([10000,10000]*3))
    return (f'{mode} '+('5 5' if mode==1 else '0 0')+' 0 ').encode()+base64.b64encode(data)+b'\n'


class CpuService(unittest.TestCase):
    def test_layout_and_domain_counts(self):
        self.assertEqual(cpu.HEAD.size,106)
        for mode,name in enumerate(cpu.CASES):
            result=cpu.trace(packet(mode),name)
            self.assertEqual(result['status'],'MEASURED')
            self.assertEqual(result['irq_delta'],[0,1,0])
            self.assertEqual(result['samples'][-1]['elapsed_ms'],54000)

    def test_reject_malformed(self):
        for raw in [packet()[:-1],packet()+b'\n',packet(1),packet(mask=1),packet(zones=16),packet(gap=750)]:
            with self.assertRaises(ValueError):
                cpu.trace(raw,'auto')
        with self.assertRaises(ValueError):
            cpu.trace(packet(1).replace(b'1 5 5 ',b'1 5 4 '),'burst')

    def test_battery_entry_is_stricter_than_idle(self):
        for mode,name in enumerate(cpu.CASES):
            for deci in (349,350,419):
                perf=dict(status='MEASURED',idle=dict(battery=[dict(battery_deci_c=deci)]),
                          rows=[dict(at_ms=80000+10000*i) for i in range(5)])
                with mock.patch.object(cpu,'decode_performance',return_value=perf):
                    raw=b'body D1 '+packet(mode)
                    if mode and deci>=350:
                        with self.assertRaisesRegex(ValueError,'battery refusal'):
                            cpu.measurement(raw,name,30)
                    else:
                        self.assertEqual(cpu.measurement(raw,name,30)['status'],'MEASURED')

    def test_thermal_stop_never_counts_as_complete(self):
        result=cpu.trace(packet(2,error=60),'soak')
        self.assertEqual(result['status'],'STOPPED')

    @unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-gcc'),'ARM cross tools')
    def test_aarch64_worker_and_governor_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            for n in (1,2):
                target=Path(tmp)/str(n)
                subprocess.run(['aarch64-linux-gnu-gcc','-O2','-static','-pthread','-Wall','-Werror',
                    '-Wno-unused-function','-I',Path(cpu.__file__).parent,'-DCPU_CASE='+str(n),
                    Path(__file__).with_name('s22plus_cpu_service_model.c'),'-o',target],check=True)
                self.assertIn('ARM aarch64',subprocess.check_output(['file',target],text=True))
                subprocess.run(['qemu-aarch64',target],check=True,timeout=8)

    @unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-gcc'),'ARM cross tools')
    def test_paced_worker_still_expires(self):
        # Exercise the compiled worker, including its real pacing sleep and
        # a deliberately stale scan. Host CPU numbers may differ from g0q.
        import os
        if not {0,1}.issubset(os.sched_getaffinity(0)):
            self.skipTest('fixed fixture requires CPUs 0 and 1')
        folder=Path(cpu.__file__).parent
        actor=(folder/'cpu_actor.inc').read_text()
        pivot='        if(now>=until){atomic_store(&halted,1);break;}'
        self.assertEqual(actor.count(pivot),1)
        actor=actor.replace(pivot,pivot+'\n'+(folder/'cpu_paced.inc').read_text())
        actor=actor.replace('if(cpu>=4){','if(cpu<2){').replace('5*(cpu-4)','5*cpu')
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'paced'
            (Path(tmp)/'cpu_actor.inc').write_text(actor)
            subprocess.run(['aarch64-linux-gnu-gcc','-O2','-static','-pthread','-Wall','-Werror',
                '-Wno-unused-function','-I',tmp,'-I',folder,'-DCPU_CASE=4',
                Path(__file__).with_name('s22plus_cpu_service_model.c'),'-o',target],check=True)
            self.assertIn('ARM aarch64',subprocess.check_output(['file',target],text=True))
            subprocess.run(['qemu-aarch64',target],check=True,timeout=8)

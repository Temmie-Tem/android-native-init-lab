"""H0, with retained FYG8 fixtures for the diagnostic and isolated PC mocks."""
from contextlib import nullcontext
from pathlib import Path
import re
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

from server573k import ROOT,STUDY,SHORT,LONG,base,s
from prepare import RDX,RDX_NODE,nodes
sys.path.insert(0,str(s.HERE.parent/'diskroot'))
import slot_pc
import server5_pc as pc


class Client(unittest.TestCase):
    def test_profiles(self):
        for name,(study,seconds) in STUDY.items():
            self.assertEqual(pc.INTACT[name],(seconds,study))
            for link in ('wifi','usb'):
                session=(['fixture'],None,None,None,seconds,None)
                with patch.object(pc,'connect',return_value=nullcontext(session)) as connect, \
                     patch.object(pc,'watch') as watch:
                    slot_pc.main(['--profile',name,link,'watch'])
                    connect.assert_called_once_with(name,link)
                    watch.assert_called_once_with(['fixture'],None,seconds,False,None,memory=True)
            with self.assertRaisesRegex(ValueError,'repack_kernel'):
                slot_pc.main(['--profile',name,'repack','server5-tmp'])

    def test_mixed_duration(self):
        with patch.dict(sys.modules,exercise=Mock()), \
             patch.object(pc,'read',return_value={'duration':1800,'study':STUDY[SHORT][0],
                                                  'ap':{'sha256':'fixture'}}):
            with self.assertRaisesRegex(ValueError,'client_study'):
                with pc.connect(LONG,'usb'):
                    self.fail('incorrect duration admitted')


class Runtime(unittest.TestCase):
    def test_profile_and_iomem(self):
        if not (ROOT/'capped/board-final/rdx_bounds.h').exists():
            self.skipTest('private server5-73k render required')
        inputs=base.MAIN/'outputs'
        logs={'p441':'2f9297571bb69d87ab6c02deaa5933bb98d05a8a0ee5ed058cfab48771c8833d',
              'p445':'66eaf4b190c845b9f3971c925960c6525a42f3c767bbe080d1d35b8de5d74d91'}
        with TemporaryDirectory(dir=ROOT) as temp:
            d=Path(temp)
            src=d/'test.c'
            src.write_text(r'''
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <endian.h>
static void acm_note(const char *stage,int v) {
    char buf[128];
    int n=snprintf(buf,sizeof buf,"<6>BV2 pid=12345 %s=%d\n",stage,v);
    if(n>=128) _exit(2);
    fputs(buf,stdout);
}
#include "server573k.inc"
int main(void) {
    int valid=k_profile("duration");
    printf("profile %d %u\n",valid,service_seconds);
    k_reservation("reg","iomem");
    return 0;
}
''')
            for compiler in ('aarch64-linux-gnu-gcc','cc'):
                sp.run([compiler,'-O2','-Wall','-Werror','-static','-I',base.HERE,
                        '-I',ROOT/'capped/board-final',src,'-o',d/'test'],check=True)
                desc=sp.check_output(['file','-b',d/'test'])
                if compiler!='cc':
                    self.assertIn(b'ARM aarch64',desc)
            def run():
                return sp.check_output([d/'test'],cwd=d,stderr=sp.DEVNULL,timeout=3,text=True)
            for data in (b'',b'1800\n',b'21600\n',b'21600',b'21600\nX',b'0\n'):
                (d/'duration').write_bytes(data)
                valid=data in (b'1800\n',b'21600\n')
                self.assertIn(f'profile {int(valid)} {21600 if valid and len(data)==6 else 1800}',run())
            (d/'reg').write_bytes(nodes(base.resolve('s22-armed')/'dtb')[RDX_NODE]['reg'])
            mem=d/'iomem'
            for key,digest in logs.items():
                raw,=inputs.glob(f's22plus-autoboot-*-{key}-h0-*/retention-1/last-kmsg.stdout.bin')
                self.assertEqual(s.sha(raw),digest)
                spans=sorted({(int(a,16),int(b,16)) for a,b in
                      re.findall(rb'PROCA: System RAM region (\S+)-(\S+) was found',raw.read_bytes())})
                self.assertEqual(len(spans),16)
                def trace(items):
                    mem.write_text(''.join(f'{a:x}-{b:x} : System RAM\n' for a,b in items))
                    return run()
                # Android System RAM is a negative control. Split only the
                # recorded overlapping interval to model the intended exclusion.
                self.assertIn('in_ram=1 limit=1/177152/1/0 value=0',trace(spans))
                start,end=RDX
                split=[(x,y) for a,b in spans for x,y in
                       ((a,min(b,start-1)),(max(end,a),b)) if x<=y]
                self.assertIn('node=1 size_kib=177152 match=1 in_ram=0 limit=1/177152/1/0 value=1',trace(split))
                self.assertIn('in_ram=1',trace(split+[(end-1,end)]))
            self.assertIn('in_ram=-1',trace([(0,0)]))
            self.assertIn('in_ram=-1',trace([]))
            (d/'reg').unlink()
            self.assertIn('node=0 size_kib=0 match=0 in_ram=0 limit=1/177152/1/0 value=0',trace(split))


if __name__=='__main__':
    unittest.main()

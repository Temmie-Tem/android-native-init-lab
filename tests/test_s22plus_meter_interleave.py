"""Short sensor interleave controls. Uses no device or physical meter."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SRC=Path(__file__).resolve().parents[1]/'workspace/public/src'
sys.path.insert(0,str(SRC))
from mainline.s22plus_soak_h0 import interleave

HEADER = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <limits.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <signal.h>
#include <time.h>
#include <assert.h>
#define SUSTAIN_SECONDS 180
struct idle_sample {
    uint64_t ms,begin,end;
    int power_error,processed,deci;
};
struct long_meter { uint64_t begin,end; int processed,deci; };
static struct { unsigned first,count,error; struct idle_sample samples[2]; } experiment;
static unsigned readings;
static uint64_t tick;
static uint64_t now_ms(void){return tick;}
static int meter_read(struct idle_sample *s){(void)s;return -EIO;}
'''
CHECKS = r'''
int main(int argc,char **argv)
{
    assert(argc==2);
    experiment.first=6;
    experiment.count=1;
    experiment.samples[0]=(struct idle_sample){70000,70000,70010,0,100,250};
    tick=71999;
    if(argv[1][0]=='2'){
        ++tick;
        assert(long_power(7,70000)<0 && readings==0 && !cpu_command('H'));
        return 0;
    }
    assert(!long_power(7,70000) && readings==1);
    if(argv[1][0]=='e'){
        assert(!sampler_start());
        assert(!sampler_end());
        return 0;
    }
    int s[2];
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET,0,s));
    sampler_fd=s[0];
    tick=130000;
    assert(!long_power(19,130000));
    struct sample_reply r={0};
    assert(recv(s[1],&r.order,sizeof(r.order),0)==sizeof(r.order));
    assert(r.order.slot==1 && r.order.ping==130000);
    tick+=900;
    assert(cpu_command('H') && readings==1);
    tick+=210;
    r.value=(struct idle_sample){131100,131105,131110,0,100,250};
    switch(argv[1][0]){
    case 'h': r.value.deci=380;break;
    case 's': r.order.slot=2;break;
    case 'p': ++r.order.ping;break;
    case 'f': ++r.value.end;break;
    case 't': tick=134000;break;
    case 'a': r.value.ms=r.value.begin=132000;r.value.end=tick=132001;break;
    case 'x': assert(long_power(20,135000)<0 && !cpu_command('H'));return 0;
    }
    if(argv[1][0]=='m')close(s[1]);
    else assert(send(s[1],&r,sizeof(r),0)==sizeof(r));
    if(argv[1][0]!='n'){
        assert(sampler_collect()<0 && power_fault && !cpu_command('H'));
    }else{
        assert(!sampler_collect() && readings==2 && !pending.ping);
        assert(history[1].begin==131105);
        tick=history[1].end+64999;
        assert(cpu_command('H'));
        tick++;
        assert(!cpu_command('H'));
    }
    return 0;
}
'''


class MeterTests(unittest.TestCase):
    def test_injection_not_available_on_board(self):
        for name in ("hot","stuck"):
            with self.assertRaises(ValueError):
                interleave.integrate("",False,name)

    def test_destination(self):
        with self.assertRaises(ValueError):
            interleave.build_h0(Path('/'))

    @unittest.skipUnless(shutil.which('cc'),'host compiler needed')
    def test_controls(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'probe.c'
            binary=root/'probe'
            source.write_text(HEADER+(interleave.HERE/'meter_interleave.inc').read_text()+CHECKS)
            subprocess.run(['cc','-std=gnu11','-Wall','-Werror','-O2',source,'-o',binary],
                           check=True,timeout=15)
            for case in ('normal','2s','eof','hot','slot','ping','future','timeout','after','expired','missing'):
                with self.subTest(case=case):
                    subprocess.run([binary,'x' if case=='expired' else case],cwd=root,timeout=3,check=True)


if __name__=='__main__':
    unittest.main()

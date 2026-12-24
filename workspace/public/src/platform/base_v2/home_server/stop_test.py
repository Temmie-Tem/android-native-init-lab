"""H0. Replay the actual guardian loop condition, RAM worker finish and
return wait on a deterministic monotonic clock. No watchdog/system actions."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
SLOTS=HERE.parent/'diskroot/slots'
PREVIOUS='f1f40d31c1'


def baseline(p):
    return sp.check_output(['git','show',PREVIOUS+':'+str(p.relative_to(HERE.parents[5]))],text=True)


def extract(s,start,end):
    pos=s.index(start)
    return s[pos:s.index(end,pos)]


def test(board,old):
    guard=(board/'board_guard.inc').read_text()
    assert guard.index('s7_operator_due(t)')<guard.index('request_disk_stop(limit)')<guard.index('life->returning=1;')
    assert '#include "download.inc"' in guard
    live=(board/'board_live.inc').read_text()
    assert 's7_sensors(zones,&skin)' in live and 's7_operator_due' not in live
    if old:
        guard=guard.replace('(active && s7_operator_due(t)) || ','')
    decision=extract(guard,'if ('+('life->stopped ||' if old else '(active && s7_operator_due'),') break;')+') return 1;'
    release=baseline(SLOTS/'return.inc') if old else (board/'return.inc').read_text()
    worker=baseline(HERE/'board_runtime.inc') if old else (board/'runtime.inc').read_text()
    finish=extract(worker,'static void s7_finish','\n}')+'\n}'
    sampler=extract(live,'static int s7_sensors','\n}')+'\n}'
    code=r'''
#include <stdint.h>
#include <stdio.h>
#include <stdatomic.h>
#include <errno.h>
#include <unistd.h>
#include <assert.h>
#include <stdlib.h>
#include "server_heat.h"
#include "storage_heat.h"
static uint64_t clock_ms=20000;
static unsigned waits,marker,operator_stop;
static int access_marker(const char *p,int mode){errno=ENOENT;return marker?0:-1;}
#define access access_marker
static uint64_t now_ms(void){return clock_ms;}
static int delay(unsigned us){waits++;clock_ms+=us/1000;return 0;}
#define usleep delay
static void acm_note(const char *p,int n){}
static int fresh(uint64_t old,uint64_t now,uint64_t limit){return old && now>=old && now-old<limit;}
static int s4_due(const char *key,uint64_t t,uint64_t start,uint64_t max){return t>=start+max;}
static struct {
    _Atomic int slot_state,slot_stop,stopped;
    int failed,armed,slot_heat,peak,battery,slot_utc;
    uint64_t last_cpu,health,gauge_end,last_ping,heat_at;
} state,*life=&state;
static struct {int rc,release,verified,samples,blocks,flushes;} proof;
#define S6_RAM ""
#define unlink(x) ((void)0)
static void operator_close(void){}
#ifndef OLD
static unsigned s7_blocks,s7_flushes;
#endif
static void s7_retire(void){}
static void s7_banner(const char *s){}
static int thermal(uint32_t *mc,int *skin){return 0;}
''' + ('' if old else (board/'operator.inc').read_text()+sampler) + finish + release + '''
static int guardian_turn(void){
    int active=1;
    uint64_t t=now_ms(),limit=2000000;
    '''+decision+r'''
    return 0;
}
int main(int argc,char **argv){
    int which=atoi(argv[1]);
    life->armed=1;life->peak=37000;life->battery=30000;
    life->slot_state=1;
    life->last_cpu=life->health=life->gauge_end=life->last_ping=now_ms();
    assert(!guardian_turn() && !life->slot_stop);
    if(which>=6){
        if(which==6){
            life->slot_heat=S4_CPU_DRAIN_MC;
            life->heat_at=now_ms()-S4_DRAIN_MS;
        }else{
#ifdef OLD
            thermal(NULL,NULL);
#else
            s7_sensors(NULL,NULL);
#endif
        }
        assert(!request_disk_stop(now_ms()+20000));
        return waits?1:0;
    }
    marker=1;
    life->slot_utc=which!=0;
    if(which==1)life->slot_state=0; /* never admitted */
    if(which==2 || which==3){ /* manager exit or failed verification */
        life->slot_state=4;proof.rc=5;
        proof.release=which==3;operator_stop=which==3;
        s7_finish();
    }
    if(which==4)life->slot_state=2;
    int due=guardian_turn();
    if(which==0 || which==5){
        /* Lost marker and no disk worker progress after latch. */
        marker=0;
        if(due || !life->slot_stop)return 1;
        clock_ms+=9999;
        if(guardian_turn())return 2;
        ++clock_ms;
        due=guardian_turn();
    }
    if(!due || !life->stopped || !life->slot_stop)return 1;
    if(which==1 && life->slot_state!=3)return 2;
    request_disk_stop(now_ms()+20000);
    return waits?3:0;
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for cc in ('cc','aarch64-linux-gnu-gcc'):
            exe=root/cc
            sp.run([cc,'-DSERVER7','-Wall','-Werror','-Wno-unused-function','-I',board,
                    *(['-DOLD'] if old else []),'-x','c','-','-o',exe],input=code,text=True,check=True)
            sp.run(['file',exe],check=True)
            if cc=='cc':
                for k in range(8):
                    rc=sp.run([exe,str(k)]).returncode
                    if rc!=int(old):raise ValueError((k,rc,old))
    print('withdrawn fails' if old else 'fixed passes','all eight stop cases')


if __name__=='__main__':
    for previous in (True,False):test(Path(sys.argv[1]),previous)

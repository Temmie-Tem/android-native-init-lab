"""Offline only. Signed parent replays and an import into a throwaway namespace."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import re
import subprocess as sp
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'mainline/kernel73_h0/s22'))
import server573 as base
from server573 import check, read, verify, s, PRIVATE
HOME=PRIVATE/'scratch/restart-trials'
DURATION=300

MAIN=base.MAIN
REVIEW={
    'restart1':('5ceade683a3cb31e2c5b2ca8d103ca51d4090b8fb44db292ba3fa72b3dcee8f4',
                '9a8b5df8a1ac0588cf0f1a429632ab9f71482fe517f54f7f15ee9cd4ed0d4ce6'),
    'stall1':('8987c39ffb193015e2a3abcca83c9382db1c229c11e1ac863474301bd3f5fe38',
              '3ff56196adad8da96a91e8622d46289e083ddfabfaa34aa7398629e09e826a8e')}


def previous():
    import s22plus_early_station_v1 as station
    import s22plus_soak12h_owner_v1 as soak
    import server573_replay
    server573_replay.W=HOME
    server573_replay.previous()
    for prefix in ('c68bf23f','2ccd7b96','a4793151'):
        run,=(MAIN/'runs/s22plus-lean').glob(prefix+'*')
        result=read(run/'result.json')
        check('legacy_closure',result['status'],'ANDROID_CLOSED_HEALTHY')
        f=run/'station'
        value=read(verify(read(run/'task.json')['station']))
        bound=read(f/'consumed.json')['owner']
        window=read(f/'soak-intent.json')['owner']
        decoded=station.decode(f,value,bound)
        report=soak.proof_bound(value,f,decoded,bound,window)['report']
        events=[json.loads(x) for x in (f/'trace.jsonl').read_text().splitlines()]
        epoch=next(e['epoch'] for e in events if 'epoch' in e)
        contacts=[(e['start'],e['due'],(e['ns']-epoch)//10**6)
                  for e in events if e.get('start') in ('H','U') and e['due']<=60]
        if prefix=='c68bf23f':
            check('loss_verdict',report['verdict'],'BOTH_LOST')
            log,=(run/'acm').glob('printk-*.log')
            check('two_banners',log.read_bytes().count(b'Linux version '),2)
        for label,slot in [('H',60),('U',0)]:
            check(label+'_before_effect',any(k==label and t==slot and 0<ms<75000
                                            for k,t,ms in contacts))
        print('signed parent',value['duration'],report['verdict'],'ms',contacts)
    for name,(init,diff) in REVIEW.items():
        w=PRIVATE/'scratch'/name
        check('review_init',read(w/'built.json')['init'],init)
        check('review_diff',s.sha(w/'capped/board-final/review.diff'),diff)
        check('planned_init',read(w/'planned.json')['init'][0],init)
    check('separate_binding',read(PRIVATE/'scratch/restart1/planned.json')['identity/binding']!=
          read(PRIVATE/'scratch/stall1/planned.json')['identity/binding'])
    print('reviewed pair and distinct bindings PASS')


def importer(name):
    root=MAIN.parents[1]
    src=PRIVATE/'outputs'/name
    ref=MAIN/'outputs/s22plus-lean-contract-20261223/task.json'
    closed=root/read(ref)['repeat_from']['path']
    old=closed.with_name('task.json')
    qualification=Path(read(old)['N']['qualification']['path'])
    script=MAIN/'tools/lean/import_delivery.py'
    target=MAIN/'outputs/s22plus-lean-images'
    with TemporaryDirectory(dir=HOME) as td:
        temp=Path(td)
        args=['bwrap','--unshare-all','--new-session','--die-with-parent','--ro-bind','/usr','/usr',
              '--ro-bind','/etc','/etc','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
              '--symlink','usr/bin','/bin','--symlink','usr/sbin','/sbin','--dev','/dev','--proc','/proc']
        for path in (root/'workspace/public/src',script,ref,closed,old,qualification,src):
            check('input',path.resolve(strict=True)==path and (path==src or path.is_relative_to(root)))
            args+=['--ro-bind',path,path]
        args+=['--bind',temp,target,'--bind',temp,temp,'--setenv','TMPDIR',temp,'--chdir',root,
               '--','python3','-B',script,src,name,'60']
        sp.run(args,check=True,timeout=110,env=dict(PATH='/usr/sbin:/usr/bin:/bin',LANG='C.UTF-8'))
        t=read(temp/name/'task.json')
        v=read(temp/name/'delivery.json')
        check('imported_ap',s.sha(temp/name/'AP.tar.md5'),s.sha(src/'AP.tar.md5'))
        check('pin',t['ap']==v['ap'] and t['ap']['sha256']==s.sha(src/'AP.tar.md5'))
        check('station',t['station']['sha256'],s.sha(temp/name/'delivery.json'))
        check('study',v['study'],'BV2-'+name.upper())
        check('duration',v['duration'],DURATION)
        check('budget',t['return_seconds'],1900)
        check('floor',t['min_battery_pct'],60)
        check('no_writer','storage' not in t)
        print(name,'isolated import PASS')


def vetoes(name="restart1"):
    """Compile just the rendered restart predicate, without reboot or I/O."""
    check("trial",name in ("restart1","restart2"))
    board=PRIVATE/'scratch'/name/'capped/board-final'
    g=(board/'board_guard.inc').read_text()
    helpers=(board/'server4_diag.inc').read_text()
    guard=g[g.index('if (!s4_expect(recovery_platform_ready(),"neutral_platform")'):
            g.index('life->returning=1;',g.index('"neutral_platform"'))]
    check('no_effect','syscall' not in guard)
    c=r"""
#include <stdint.h>
#include <stdio.h>
static uint64_t now_ms(void){return 140000;}
static int ready=1;
static int recovery_platform_ready(void){return ready;}
static void s4_end(const char *name,int64_t value,int64_t limit,uint64_t t)
{
    printf("%s %lld %lld %llu\n",name,(long long)value,(long long)limit,(unsigned long long)t);
}
""" + g[g.index('static int fresh('):g.index('#include "server4_diag.inc"')] + (
    helpers[helpers.index('#define S4_TEST'):helpers.index('static int s4_reason')]) + r"""
int main(void)
{
    struct {int failed,stopped,armed,slot60;uint64_t neutral,health,epoch;} l={0,0,1,1,139990,139000,58001},*life=&l;
    struct {uint64_t ping_ms,cpu_ms,battery_ms;int peak_mc,battery_mc;} w={139990,139900,130000,44800,33500};
    uint64_t limit=260000;
    for(int i=FIRST;i<=LAST;i++) {
        switch(i) {
        /* Recorded effect ages and last ring temperatures. Other ages synthetic. */
        case -2: l.epoch=140000-79951; l.neutral=w.ping_ms=140000-211;
                 w.peak_mc=34200; w.battery_mc=26000; break;
        case -1: l.epoch=140000-79756; l.neutral=w.ping_ms=140000;
                 w.peak_mc=37900; w.battery_mc=28300; break;
        case 0: l.epoch=58001; l.neutral=w.ping_ms=139990; break;
        case 1: ready=0; break;
        case 2: ready=1; l.failed=1; break;
        case 3: l.failed=0; l.stopped=1; break;
        case 4: l.stopped=0; l.armed=0; break;
        case 5: l.armed=1; l.slot60=0; break;
        case 6: l.slot60=1; w.ping_ms--; break;
        case 7: l.neutral=w.ping_ms=139000; break;
        case 8: l.neutral=w.ping_ms=139990; w.cpu_ms=139250; break;
        case 9: w.cpu_ms++; w.battery_ms=105000; break;
        case 10: w.battery_ms++; l.health=135000; break;
        case 11: l.health++; w.peak_mc=65000; break;
        case 12: w.peak_mc--; w.battery_mc=45000; break;
        case 13: w.battery_mc--; limit=140000; break;
        case 14: limit=260000; l.epoch=58000; break;
        }
        do {
""" + guard + """
            puts("allowed");
        }
        } while(0);
    }
}
"""
    first,last=(-2,14) if name=='restart2' else (0,13)
    c=f'#define FIRST {first}\n#define LAST {last}\n'+c
    with TemporaryDirectory(dir=HOME) as td:
        binary=Path(td)/'diagnostics'
        for compiler in ('aarch64-linux-gnu-gcc','cc'):
            sp.run([compiler,'-Wall','-Werror','-O2','-x','c','-','-o',binary],input=c,text=True,check=True)
            print(sp.check_output(['file','-b',binary],text=True).split(',')[1])
        lines=sp.check_output([binary],text=True,timeout=4).splitlines()
    expected=['platform 0 1','helper 1 0','stopped 1 0','armed 0 1','slot60 0 1',
              'ping 139989 139990','feed_ms 1000 1000','cpu_ms 750 750','gauge_ms 35000 35000',
              'health_ms 5000 5000','cpu_mc 65000 65000','bat_mc 45000 45000','uptime_ms 140000 140000']
    if name=='restart2':
        expected.append('effect_ms 82000 82000')
    check('vetoes',lines,['allowed']*(1-first)+['neutral_'+r+' 140000' for r in expected])
    print('PASS neutral positive and',len(expected),'refusals with measured values and limits')


def replay(*folders):
    """Validate the historical challenges offline, without running the owner."""
    import s22plus_early_station_v1 as station
    for folder in map(Path,folders):
        check('closed',read(folder/'result.json')['status'],'ANDROID_CLOSED_HEALTHY')
        value=read(verify(read(folder/'task.json')['station']))
        r=read(folder/'station/route-consumed.json')
        raw=bytes.fromhex(r['raw'])
        check('signed_primary',station.route_request(raw,value)==r['boot'])
        sent=int.from_bytes(raw[56:64],'big')
        text=''.join(f.read_text(errors='replace') for f in sorted((folder/'acm').glob('printk-*.log')))
        boots=text.split('TRIAL check=boot_tag ')[1:]
        check('boots',len(boots),2)
        def field(key,which='value'):
            return int(re.search(r'check='+key+r' [^\n]*?'+which+r'=(\d+)',boots[0])[1])
        start=field('primary')
        last=field('verified_feed')
        at=field('neutral_restart','ms') if 'check=neutral_restart ' in boots[0] else field('withhold','ms')
        if not 75000<=at-start<82000:
            raise ValueError(f'check=effect_ms value={at-start} limit=75000..81999')
        check('pending','status=-1' in boots[1])
        end=int(re.search(r'S4_END name=end_request value=1 limit=0 uptime_ms=(\d+)',boots[1])[1])
        cpu,battery=(int(re.findall(r'check='+key+r' value=(\d+)',boots[0])[-1])
                     for key in ('cpu_mc','battery_mc'))
        expected={'BV2-RESTART1':(79951,211,34200,26000),'BV2-STALL1':(79756,0,37900,28300)}
        check('historical_guard_inputs',(at-start,at-last,cpu,battery),expected[value['study']])
        print(value['study'],'sent',sent,'silent end if repeated',sent+8000,'actual stop',end,
              'effect',at-start,'feed age',at-last)


def trace(name,tag):
    """Recheck a completed VM console alongside the one-shot decision."""
    check('fixture',(name in REVIEW or name=='restart2') and bool(re.fullmatch(r'[a-z0-9-]+',tag)))
    folder=PRIVATE/'scratch'/name/('trial-'+tag)
    text=(folder/'console.log').read_text(errors='replace')
    mode=re.search(r'VM guardian ready ms=\d+ mode=([a-z]+)',text)[1]
    full=mode not in ('silent','invalid','repro')
    rows=text.split('VM guardian ready ')[1:]
    check('starts',len(rows),2 if full else 1)
    check('consumed',(folder/'route-consumed.json').is_file(),full)
    for i,row in enumerate(rows):
        check('early_arm',len(re.findall(r'VM armed .*starts=1 pings=0 stops=0',row)),1)
        check('identity',row.count('check=boot_tag '),1)
        primary=full and i==0
        check('admission',row.count('check=primary '),int(primary))
        check('action',row.count('check=verified_feed '),int(primary))
        check('terminal',row.count('VM intercepted RESTART2 download'),int(not primary))
        if name=='restart2' and mode!='offline':
            steps=re.findall(r'check=station_step value=(\d+)',row)
            check('ordered_station',steps,['16','18','22','24'])
            check('one_request',row.count('check=route_sent value=1 '),1)
            if mode=='normal' and not primary and tag=='lag':
                ms=int(re.search(r'check=route_reply_bytes value=-1 limit=32 ms=(\d+)',row)[1])
                if not 47000<ms<90000:
                    raise ValueError(f'check=delayed_poll_ms value={ms} limit=47001..89999')
        if primary:
            start=int(re.search(r'check=primary value=(\d+)',row)[1])
            end=int(re.search(r'check=verified_feed .*ms=(\d+)',row)[1])
            if not 75000<=end-start<82000:
                raise ValueError(f'check=primary_ms value={end-start} limit=75000..81999')
    check('watchdog_open',len(re.findall(r'VM end .*starts=1 pings=\d+ stops=0',rows[-1])),1)
    terminal=int(re.search(r'VM intercepted RESTART2 download ms=(\d+)',rows[-1])[1])
    if terminal>=265000:
        raise ValueError(f'check=download_ms value={terminal} limit=264999')
    print('PASS',name,mode,'boots',len(rows),'final uptime ms',terminal)


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='previous':
        previous()
    elif sys.argv[1]=='vetoes':
        vetoes(*sys.argv[2:])
    elif sys.argv[1]=='replay':
        replay(*sys.argv[2:])
    elif sys.argv[1]=='trace':
        trace(*sys.argv[2:])
    else:
        check('trial',sys.argv[1] in REVIEW or sys.argv[1]=='restart2')
        importer(sys.argv[1])

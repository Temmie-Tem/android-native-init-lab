"""H0-only heat and stale-probe inputs after promotion."""
import os
import re
import shutil
import sys

from server4_thermal import STOP
from server4 import WORK, INITRD, base, require, sha, sk


def build(kind):
    src=WORK/'capped/vm-long'
    out=WORK/f'capped/vm-{kind}'
    out.mkdir()
    for p in src.iterdir():
        if p.suffix in ('.inc','.c','.h'):
            shutil.copyfile(p,out/p.name)
    shutil.copytree(src/'keys',out/'keys')
    binding=os.urandom(32)
    (out/'keys/binding').write_bytes(binding)
    if kind=='stale':
        p=out/'handoff.inc'
        p.write_text(base.only(p.read_text(),'s4_probe_start(start);',
                               's4_probe_start(start); if (life->head) sleep(9);'))
    else:
        p=out/'board_live.inc'
        text=base.only(p.read_text(), '*skin=30000;', '''*skin=30000;
    static unsigned test;
    if (life->head) {
        /* First spike clears. The following full sequence must stop. */
        mc[16]=test==1 ? S4_CPU_STOP_MC-1 : S4_CPU_STOP_MC;
        dprintf(2,"S4_SCAN n=%u mc=%u\\n",test++,mc[16]);
    }''')
        p.write_text(base.only(text, 'if (s4_reason(&m.current)) break;', '''if (zones[16]>=S4_CPU_STOP_MC-1)
            dprintf(2,"S4_HOT cpu=%d reason=%u\\n",m.current.cpu_mc,m.current.reason);
        if (s4_reason(&m.current)) break;'''))
    flags=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM']
    base.compile_init(out,1800,flags)
    # As in the other RAM fault fixtures, add a second compressed newc
    # fragment only to the VM. Neither the BOOT nor production keys enter.
    # Preserve the station transport's unprivileged access after drop().
    patch={'init':((out/'init').read_bytes(),0o100500,0,0,0),
           'identity/binding':(binding,0o100400,65534,65534,0)}
    (out/INITRD).write_bytes((src/INITRD).read_bytes()+sk.archive(patch))
    (out/'public.sha256').write_text(sha(out/INITRD))


def run(name,kind):
    import exercise as vm
    import server1_vm as harness
    vm.command=harness.command
    dst=WORK/name
    # The http observer stops after station setup.
    vm.run(WORK/f'vm-{kind}',dst,'http')
    log=(dst/'console.log').read_text(errors='replace')
    import server1_pc as pc
    record,=pc.reasons(log.splitlines())
    print(record)
    require(log.index('S4_END ')<log.index('SOAK return active=1 armed=1') and
            'VM finishing' not in log and 'VM intercepted RESTART2 download' in log and
            re.search(r'^VM end ms=\d+ arm_us=\d+ starts=1 pings=\d+ stops=0$',log,re.M)
            and not (dst/'shutdown.json').exists(),'incorrect fault return')
    if kind=='stale':
        fields=dict(pair.split('=') for pair in record.split()[1:])
        require(fields['name'] in ('guard_health_ms','health_ms') and
                int(fields['value'])==int(fields['uptime_ms'])-int(fields['last_ok_ms'])>=5000
                and int(fields['limit'])==5000 and int(fields['probe_ms'])>int(fields['last_ok_ms']),
                'wrong stale diagnosis')
        print('Stale probe, single captured cause and armed return PASS')
        return
    require(f'name=cpu_mc value={STOP} limit={STOP} ' in record,'wrong heat diagnosis')
    readings=re.findall(r'^S4_HOT cpu=(\d+) reason=(\d+)$',log,re.M)
    require(readings==[(str(STOP-1),'0'),(str(STOP),'1')],'temperature transition')
    scans=[int(x) for x in re.findall(r'^S4_SCAN n=\d+ mc=(\d+)$',log,re.M)]
    require(scans==[STOP,STOP-1,STOP,STOP,STOP],f'check=scans value={scans} limit=spike_then_three')
    feeds=re.findall(r'^RAM feed \d+ (\d+) \d+$',log,re.M)
    ends=re.findall(r'^VM intercepted RESTART2 download ms=(\d+)$',log,re.M)
    require(len(feeds)==len(ends)==1 and 0<int(ends[0])-int(feeds[0])<15000 and
            log.index('RAM feed')<log.index('S4_HOT')<log.index('G0Q_RAM_PARK error=72') and
            'SOAK return active=1 armed=1 rows=1' in log and 'VM finishing' not in log and
            re.search(r'^VM end ms=\d+ arm_us=\d+ starts=1 pings=\d+ stops=0$',log,re.M)
            and not (dst/'shutdown.json').exists(),'incorrect heat return')
    print(f'{STOP-1} accepted, {STOP} HOT, armed return PASS',int(ends[0])-int(feeds[0]),'ms after feed')


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='build':
        for kind in ('hot','stale'):
            build(kind)
    else:
        run(sys.argv[1],sys.argv[2])

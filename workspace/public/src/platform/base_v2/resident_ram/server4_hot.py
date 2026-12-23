"""H0-only temperature input at the existing thermal reader, once service is armed."""
import os
import re
import shutil
import sys

from server4 import WORK, INITRD, base, require, sha, sk


def build():
    src=WORK/'capped/vm-long'
    out=WORK/'capped/vm-hot'
    out.mkdir()
    for p in src.iterdir():
        if p.suffix in ('.inc','.c','.h'):
            shutil.copyfile(p,out/p.name)
    shutil.copytree(src/'keys',out/'keys')
    binding=os.urandom(32)
    (out/'keys/binding').write_bytes(binding)
    p=out/'board_live.inc'
    text=base.only(p.read_text(), '*skin=30000;', '''*skin=30000;
    static unsigned test;
    if (life->head) mc[16]=test++ ? 65000 : 64999;''')
    p.write_text(base.only(text, 'if (m.current.reason) break;', '''if (zones[16]>=64999)
            dprintf(2,"S4_HOT cpu=%d reason=%u\\n",m.current.cpu_mc,m.current.reason);
        if (m.current.reason) break;'''))
    flags=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM']
    base.compile_init(out,1800,flags)
    # As in the other RAM fault fixtures, add a second compressed newc
    # fragment only to the VM. Neither the BOOT nor production keys enter.
    # Preserve the station transport's unprivileged access after drop().
    patch={'init':((out/'init').read_bytes(),0o100500,0,0,0),
           'identity/binding':(binding,0o100400,65534,65534,0)}
    (out/INITRD).write_bytes((src/INITRD).read_bytes()+sk.archive(patch))
    (out/'public.sha256').write_text(sha(out/INITRD))


def run(name):
    import exercise as vm
    import server1_vm as harness
    vm.command=harness.command
    dst=WORK/name
    # The http observer stops after station setup. This fixture uses the
    # ordinary HTTP service, with no freeze or other injected fault.
    vm.run(WORK/'vm-hot',dst,'http')
    log=(dst/'console.log').read_text(errors='replace')
    readings=re.findall(r'^S4_HOT cpu=(\d+) reason=(\d+)$',log,re.M)
    require(readings==[('64999','0'),('65000','1')],'temperature transition')
    feeds=re.findall(r'^RAM feed \d+ (\d+) \d+$',log,re.M)
    ends=re.findall(r'^VM intercepted RESTART2 download ms=(\d+)$',log,re.M)
    require(len(feeds)==len(ends)==1 and 0<int(ends[0])-int(feeds[0])<15000 and
            log.index('RAM feed')<log.index('S4_HOT')<log.index('G0Q_RAM_PARK error=72') and
            'SOAK return active=1 armed=1 rows=1' in log and 'VM finishing' not in log and
            re.search(r'^VM end ms=\d+ arm_us=\d+ starts=1 pings=\d+ stops=0$',log,re.M)
            and not (dst/'shutdown.json').exists(),'incorrect heat return')
    print('64999 accepted, 65000 HOT, armed return PASS',int(ends[0])-int(feeds[0]),'ms after feed')


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='build':
        build()
    else:
        run(sys.argv[1])

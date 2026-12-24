"""Reuse the v13h checks. Add the complete six-hour series and lease coverage."""
from pathlib import Path
import re
import sys
import json

tests=Path(__file__).resolve().parents[1]/'base_v13/tests'
parent=tests/'results.py'
work=Path(sys.argv[1]).resolve()
assert __debug__ and int((work/'duration').read_text())==21600
src=parent.read_text()
def swap(old,new):
    global src
    assert src.count(old)==1, old
    src=src.replace(old,new)

# Exercise the unchanged charger and loss paths in this identity too. The
# long service boot covers steady, skipped pulse and the CT4/TLS suite.
assert src.count('1800')==6
src=src.replace('1800','21600')
swap('    times.update(steady=cap,cooled=cap)', '    times.update(crash=552,freeze=552)')
swap("    live={'ssh'}","""    live={'ssh','radio','wifi-fail'}
    early.update({'hot':('H',8,9),'missing':('L',20,21),'cooled':('T',695,706),
                  'p-readback':('B',6,8),'p-changed':('B',10,12)})
    primary=readback((d/'vm-p-readback/console.log').read_bytes())
    alternate=readback((d/'vm-readback-clock/console.log').read_bytes())
    assert 6<=alternate['return_s']<8""")
swap("else ('full','soak')", "else ('soak',)")
swap("if cap==552:\n    checks['p-readback']", "if cap==21600:\n    checks['p-readback']")
src=src.split("(d/'guest-results.json')")[0]
ctx={'__file__':str(parent)}
exec(compile(src,str(parent),'exec'),ctx)

def require(ok,name,got,limit):
    if not ok:
        raise ValueError(f'check={name} value={got} limit={limit}')
checks=ctx['checks']
raw=(work/'vm-tls-soak/console.log').read_text(errors='replace')
assert 'H0_SKIPPED_ONE_PULSE' in raw and 'H0_ERROR' not in raw
assert 'SIX_READ_END' in raw and 'kicks=3 done=3 expected=3' in raw
assert 'status=0080 soc256=25603' in raw and 'Y2Q extended to 21600' in raw
assert 'Y2Q_OFF danger' not in raw and raw.count('Y2Q_SIM mode=14 post=1')==1
assert 'Y2Q stay return check=admission-or-pulse' in (work/'vm-cooled/console.log').read_text()
pattern=r'^SIX tick=(\d+) real=(\d+) kb=(\d+) (\d+) (\d+) mem=(\d+) tasks=(\d+) oom=(\d+) lease=(\d+)/(\d+)/(\d+) table=(\d+) sample_s=(\d+) deadline_s=(\d+)$'
samples=[list(map(int,m.groups())) for m in re.finditer(pattern,raw,re.M)]
require(len(samples)==72,'observations',len(samples),72)
prior=0
for want,row in zip(range(270,21600,300),samples,strict=True):
    tick,now,avail,slab,shmem,mem,pids,oom,began,ttl,gen,size,sample,deadline=row
    require(want==tick and 0<=now-tick<=2,'cadence',now,tick)
    require(mem>0 and mem<=512<<20 and not oom,'memory_and_oom',(mem,oom),'536870912_and_zero')
    require(0<pids<=96,'pids',pids,'1..96')
    require(prior<=gen and 0<=now-began<ttl,'lease',(gen,now-began),(prior,ttl))
    require(0<=now-sample<=15 and deadline==21600,'telemetry',(now-sample,deadline),'15_and_21600')
    prior=gen
require(prior>samples[0][10],'renewal',prior,'increase')
require(len(checks['soak']['light'])==71,'service_samples',len(checks['soak']['light']),71)
for line in checks['soak']['light']:
    require(line[-2:]==[0,0],'ssh_http',line[-2:],'both_zero')
record={name:{'first':v[0],'last':v[-1],'min':min(v),'max':max(v),'delta':v[-1]-v[0]}
        for name,v in zip('due now available_KiB slab_KiB shmem_KiB memory_B tasks oom lease_start ttl generation table_bytes sample_s deadline'.split(),zip(*samples),strict=True)}
checks['soak']['observation']=record
(work/'guest-results.json').write_text(json.dumps(checks,indent=2)+'\n')
print('PASS',len(checks),'six hours',checks['soak']['seconds'],'measurements',len(samples))
for name in ['memory_B','available_KiB','slab_KiB','shmem_KiB','generation','tasks','oom','table_bytes']:
    print(name,record[name])

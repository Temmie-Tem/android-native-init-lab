"""Reuse the CT2 signed local mirror and isolated VM. There is no PC client."""
from pathlib import Path
import sys

local=Path(__file__).resolve().parent
old=local.parents[1]/'ct2/tests'
sys.path.insert(0,str(old))
source=(old/'vm.py').read_text().split('from results import verify')[0]
def change(before,after):
    global source
    assert source.count(before)==1,before
    source=source.replace(before,after)

change("('legacy','trusted','untrusted','full')","('untrusted','full','offline','no-lease','fast')")
change("(local if name=='vm-pc' else here)","local")
change("for name in ('vm-setup','vm-pc'):",'''# Only virtual, non-routed addresses in documentation fixtures. Distinct /24s.
stations=[str(ipaddress.IPv4Address((203<<24)+((90+i)<<8)+4)) for i in range(6)]
for name in ('vm-setup','vm-pc'):''')
change(".replace('WEB',str(web))",".replace('TIMESERVERS',' '.join(stations)).replace('WEB',str(web))")
start=source.index("sp.run(['aarch64-linux-gnu-gcc'",source.index("add('vm-peer'"))
source=source[:start]+'''
clock=(local.parent/'shared/nettime.py').read_text()
import ast
setting,=[x for x in ast.parse(clock).body if isinstance(x,ast.Assign) and x.targets[0].id=='SERVERS']
names=ast.literal_eval(setting.value)
add('ntp-stub',(local/'ntp-stub').read_text().replace('NTP_NAMES',repr(names)))
if case=='offline':
    add('no-time','')
if case=='no-lease':
    add('vm-setup','#!/bin/sh\\nexec sleep 550\\n',0o700)
''' +source[source.index('ca=tls(p,add)'):]
change("p/'ct1.zst'","p/'ct3.zst'")
change("(local.parent/'ct-step').read_bytes()","(local.parents[1]/'ct3/ct-step').read_bytes()")
change("script=(local.parent/'ct-step').read_text()", """script=(local.parents[1]/'ct3/ct-step').read_text()""")
change("add('seed/fixture','')",'''add('seed/fixture','')
base=dict(read(sp.check_output(['zstd','-dc',p/rd if rd!='initrd.gz' else p/'candidate/initrd.gz'])))
if case in ('full','untrusted'):
    inside=base['seed/inside'][0].decode()
    extra='    run pressure 75 python3 -IB /pressure.py'
    extra+='\\n    run fill_record 26 /ct-step fill'
    add('seed/inside',inside.replace('    run wait_load',extra+'\\n    run wait_load'),0o755)
    add('seed/pressure.py',(local/'pressure.py').read_bytes())
    observe=base['seed/observe.py'][0].decode().replace("'before','after','rejoin'","'before','after','rejoin','fill'")
    add('seed/observe.py',observe,0o644)
''')
change("    add('seed/ct-step',script,0o755)","    add('seed/ct-step',script.replace('rejoin|load)','rejoin|fill|load)'),0o755)")
change("12 15 30 45 60 70 70 70 70 70 5","10 8 10 12 15 20 25 30 45 60 60 60 60 60 60 10")
change("cat /ct/extra /run/ct1.log /ct/inside.log","cat /ct/extra /run/ct1.log /ct/inside.log /run/lease.reason /run/time-check /run/board/status")
change("4','320","4','630")
source=source.replace('timeout=330','timeout=640').replace('monotonic()+315','monotonic()+625')
change(" and (case=='tls-legacy' or b'SHELL_200_OK' in data)","")
change("label='tls-'+case","fixture=fixture.replace('shift=2,sleep=off','shift=0,sleep=off')\nlabel='tls-'+case")
exec(compile(source,str(old/'vm.py'),'exec'))

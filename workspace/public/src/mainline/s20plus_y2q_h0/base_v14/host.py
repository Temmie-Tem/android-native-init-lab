"""Check both stock-duration roots and replay archived phone observations."""
from pathlib import Path
import os
import py_compile
import re
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from pins import images,configs

here=Path(__file__).resolve().parent
base=here.parent/'base_v13'
tests=base/'tests'
sys.path.insert(0,str(base))
assert __debug__
os.nice(10)
short,long,raw,operator,donor,old_long=map(Path,sys.argv[1:])
import build as b
import launch
import config
config.HASH=images
from ramdisk import sha

def replace(code,a,t):
    assert code.count(a)==1,a
    return code.replace(a,t)

# Retain the base host assertions, but reproduce from the pinned v13s
# data archive for both profiles. No 7.2 board bytes enter v14.
with TemporaryDirectory(dir=short/'tmp') as tmp:
    tmp=Path(tmp)
    for f in here.glob('*.py'):
        py_compile.compile(str(f),cfile=str(tmp/'syntax.pyc'),doraise=True)
    sp.run(['bash','-n',here/'check.sh'],check=True)
    variants={}
    for name in ('reproduce','stay'):
        source=tests/(name+'.py')
        code=source.read_text()
        if name=='reproduce':
            code=replace(code,"        build.make(donor,operators,profile,True)",
                         "        (out/'tmp').mkdir()\n        with templates(build):\n            build.make(donor,operators,profile,True)")
            code="import sys\nsys.path.insert(0,"+repr(str(here))+")\nfrom launch import templates\n"+code
            code=replace(code,"assert build.runtime(donor,loader_only=True).endswith((d/'obj-board'/build.IMAGE).read_bytes())",
                         "assert build.r.sha(d/'obj-board'/build.IMAGE)=="+repr(images['board']))
        else:
            code=replace(code,"else 's20-ssh-20261224-'","else ('s20-ssh-20261225-' if run==53 else 's20-ssh-20261224-')")
            code=replace(code,'with TemporaryDirectory() as tmp:',"runs.append((53,'014756'))\nwith TemporaryDirectory() as tmp:")
        out=tmp/(name+'.py')
        out.write_text('__file__='+repr(str(source))+'\n'+code)
        variants[name]=out
    file=tests/'host.py'
    code=replace(file.read_text(),"tests/(test+'.py')","variants.get(test,tests/(test+'.py'))")
    code=replace(code,"check(long,'half-hour',short)","check(long,'half-hour',donor)")
    sys.argv=sys.argv[:-1]
    ctx={'__file__':str(file),'variants':variants}
    exec(compile(code,str(file),'exec'),ctx)

old='cdaadc6305b8ea872d5492524d4e55edefbdf26ad817718bafda3335737b5a56'
assert sha(old_long/'packaged/AP.tar.md5')==old
b.RUNTIMES[old]=('d213debfb8054f0988e221ba18e210e656bb64fb2ecb7d445a031fc96970e87d',
                 'dfc0db79feb4356477b010d1adc8cd0ba2d6acb270e565f6b3b4823e8e646197')
identities={'init','etc/ssh/host','etc/ssh/lab.pub','etc/test-known','seed/etc/ssh/host','seed/etc/ssh/lab.pub'}
for previous,out,data in ((donor,short,ctx['a']),(old_long,long,ctx['b'])):
    ref=b.runtime(previous)
    assert set(ref)==set(data)
    change={'usr/bin/supervise':launch.supervisor,'etc/systemd/system/ct1.service':launch.unit}
    assert {k for k in data if ref[k]!=data[k]}==identities|set(change)
    for key,fn in change.items():
        assert data[key][0]==fn(ref[key][0].decode()).encode()
    assert b"DelegateSubgroup=host" in data['etc/systemd/system/ct1.service'][0]
    assert b"echo '+memory +cpu +pids' >cgroup.subtree_control" in data['usr/bin/supervise'][0]
    assert all(data[key][1:]==ref[key][1:] for key in ref)
    assert (out/'s20').read_bytes()==(previous/'s20').read_bytes()==(out/'ct1-client').read_bytes()
    for name in ('host.openssh','client','ct-operator','ct-host'):
        assert (out/'keys'/name).read_bytes()!=(previous/'keys'/name).read_bytes()
    assert b'DIAG_CG' not in (out/'obj-board'/b.IMAGE).read_bytes()
    assert (out/'return_seconds').read_bytes()==(previous/'return_seconds').read_bytes()
    for target in configs:
        assert sha(out/('obj-'+target)/'.config')==configs[target]
        image=(out/('obj-'+target)/b.IMAGE).read_bytes()
        assert set(re.findall(rb'Linux version ([-+.a-zA-Z0-9_]+)',image))=={b'7.3.11-y2q-acm-h0'}
    print('v13 comparison', (out/'duration').read_text().strip(),len(ref)-len(identities)-len(change),'identical, six identities, two launch templates')
for name in ('guardian.h','off.h','thermal.h','battery.h','admission.h','extend.h','stop.h'):
    assert (short/'linux/init'/name).read_bytes()==(base/'init'/name).read_bytes()

# Run 54 records, deliberately not the edited summary or a simulated log.
folder=raw/'s20-ssh-20261225-015939'
text=(folder/'watch.txt').read_text()
lines=[line for line in text.splitlines() if line.startswith('V13P row=')]
rows=[dict(item.split('=',1) for item in row.split() if '=' in item) for row in lines]
assert [int(row['row']) for row in rows]==list(range(9))
assert all(x['reconnects']=='0..0' and x['bcm_errors']=='0/0' and x['n']=='98' for x in rows)
for i in (1,3,5,7):
    triplet=[int(row['input_uA']) for row in rows[i-1:i+2]]
    delta=triplet[1]-(triplet[0]+triplet[2])//2
    assert f'delta_uA={delta} ' in text
    print('window',i,'delta_uA',delta,'votes',rows[i]['aggregate'],'pm',rows[i]['pm'])
assert rows[7]['cpu1']=='1/1' and all(r['cpu1']=='0/0' for r in rows[::2])
assert 'post_disable_cpu1 value=1 limit=1' in text
print('CPU1',[(r['entries'],r['residency_us']) for r in rows[6:]])
print('reference_uA',sum(int(r['input_uA']) for r in rows[::2])/5)
panel=(folder/'panel-admit.txt').read_text()
for token in ('confirmed=1','admitted=1','dpu_quiet=1','dsi_complete=1','trigger=3 completed=3','adc_valid=1'):
    assert token in panel, token

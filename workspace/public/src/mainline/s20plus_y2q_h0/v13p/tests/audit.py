"""Apply all base AP and loader checks, with exact v13p image and DT pins."""
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

source = Path(__file__).resolve().parents[1]
base = source.parent/'base_v13'
sys.path.insert(0,str(source))
from board import IMAGES

def domains(data):
    def node(name):
        return data.split(name+b' {',1)[1].split(b'};',1)[0]

    assert data.count(b'domain-idle-states =') == 1 and b'cpu-idle-states =' not in data
    silver = node(b'cpu-sleep-0-0')
    assert b'local-timer-stop;' in silver and b'arm,psci-suspend-param = <0x40000004>' in silver
    state = re.search(rb'phandle = (<[^>]+>);',silver)[1]
    assert b'domain-idle-states = '+state+b';' in node(b'power-domain-cpu1')

def check_tree(dt,reference,tree):
    with TemporaryDirectory() as tmp:
        expected=Path(tmp)/'expected.dtb'
        shutil.copyfile(reference,expected)
        sp.check_call(['fdtput','-tu',expected,'/','samsung,server-seconds','1800'])
        sp.check_call(['fdtput','-ts',expected,'/chosen','bootargs','rdinit=/init'])
        root='/psci/power-domain-cpu'
        for cpu in list('0234567')+['-cluster0']:
            sp.check_call(['fdtput','-d',expected,root+cpu,'domain-idle-states'])
        data=tree(dt)
        assert data==tree(expected)
        domains(data)

def controls(rows,work):
    assert rows['usr/bin/v13p'][0]==(work/'study').read_bytes()
    assert rows['etc/systemd/system/ct1.service'][0]==(source/'idle.service').read_bytes()
    assert rows['usr/bin/power-read'][0]==(source/'power-read').read_bytes()
    for name in ('panel','heartbeat'):
        assert rows['usr/bin/'+name][0]==(base/'guest'/name).read_bytes()
    for name in ('thermal','off','guardian','battery','admission','extend','stop'):
        path='init/'+name+'.h'
        assert (base/path).read_bytes()==(work/'linux'/path).read_bytes()
    model=sp.check_output(['patch','-s','--fuzz=0','-o','-',source/'probe.h',
                           source/'tests/model.patch'])
    assert model==(work/'linux/init/probe.h').read_bytes()
    script=(work/'s20').read_text()
    assert "args==['power']" in script and 'heartbeat && power-read' in script
    assert 'sudo' not in script
    compile(script,'s20','exec')

file=base/'tests/audit.py'
code=file.read_text()
def replace(old,new,count=1):
    global code
    assert code.count(old)==count, old
    code=code.replace(old,new)

replace('from config import HASH, IMAGE','from config import IMAGE')
replace("['rdinit=/init','cpuidle.off=1']","['rdinit=/init']",2)
replace(r"assert re.sub(rb'\s+samsung,server-seconds = <[^>]*>;',b'',tree(board)) == tree(inputs/'reference.dtb')",
        "assert cap==1800\n    check_tree(board,inputs/'reference.dtb',tree)")
replace('for f in trees:', 'for f in trees:\n    domains(tree(f))')
replace('src=r.here','controls(rows,d)\nsrc=r.here')
exec(compile(code,str(file),'exec'),dict(__file__=str(file), HASH=IMAGES, domains=domains,
                                        check_tree=check_tree,controls=controls))

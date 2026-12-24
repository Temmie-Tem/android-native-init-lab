"""Use the original v1.3 checks with a 1408 MiB virtual memory budget."""
from pathlib import Path
import re
import runpy
import sys
from unittest.mock import patch
from pins import configs,images

base=Path(__file__).resolve().parents[1]/'base_v13'
tests=base/'tests'
sys.path[:0]=[str(tests),str(base)]
import config
config.pins=configs
config.HASH=images
assert __debug__

def once(code,a,b):
    assert code.count(a)==1,a
    return code.replace(a,b)

def guest(code):
    # Only the guest mock uses a synthetic handoff log. Move its no-map
    # slot and seed together. No changes to the phone DT or actual loader.
    assert code.count('2048M')==2
    code=code.replace('2048M','1408M')
    return once(code,"heap = '/reserved",'''def relocate():
    get=lambda *args:sp.check_output(['fdtget',*args],text=True).split()
    root='/reserved-memory'
    slot,=(k for k in get('-l',dt,root) if k.startswith('handoff-reserved@'))
    high,old,upper,length=map(int,get('-tu',dt,root+'/'+slot,'reg'))
    assert high==upper==0 and length==10<<20 and old<=virt.BASE-virt.GUARD
    assert virt.BASE-virt.GUARD+(m/'seed.ram').stat().st_size<=old+length
    move=256<<20
    put('-r',dt,root+'/'+slot)
    new=root+'/handoff-reserved@'+format(old-move,'x')
    put('-c',dt,new)
    put(dt,new,'no-map')
    put('-tu',dt,new,'reg','0',str(old-move),'0',str(length))
    virt.BASE-=move
    memory,=(k for k in get('-l',dt,'/') if k.startswith('memory@'))
    high,low,upper,size=map(int,get('-tu',dt,'/'+memory,'reg'))
    assert not high and not upper and size==2048<<20
    assert low<=old-move and old-move+length<=low+(1408<<20)
    put('-tu',dt,'/'+memory,'reg','0',str(low),'0',str(1408<<20))
relocate()
heap = '/reserved''')

def slots(code):
    # The real source slots are above the end of a smaller contiguous VM.
    # 384 MiB of boot RAM + one 1024 MiB DIMM in the next aligned window
    # covers the original trampoline, input, stack, DT and kernel locations.
    # A blank pflash enables GED. QEMU starts at the same loader trampoline.
    code=once(code,"'2048M'","'384M,slots=1,maxmem=1408M'")
    code=once(code,"args[2] += ',memory-backend=vmram'",'''args[2] += ',acpi=on,gic-version=3'
 rom=outroot/'blank.rom'
 if not rom.exists():rom.write_bytes(bytes(4096))
 args+=['-bios',str(rom),'-device','pc-dimm,memdev=vmram']''')
    code=once(code,'size=2048M','size=1024M')
    code,n=re.subn(r'offset = a - 0x[a-fA-F0-9]+', 'offset = a - (2 << 30)',code)
    assert n==1
    code=once(code,'offset + n > 2048 << 20','offset + n > 1024 << 20')
    return code

module=sys.argv.pop(2)
assert module in ('vm','guest','slots','audit','results')
path=tests/(module+'.py')
if module=='slots':
    exec(compile(slots(path.read_text()),str(path),'exec'),{'__file__':str(path)})
else:
    original=Path.read_text
    def read(file,*args,**kw):
        data=original(file,*args,**kw)
        return guest(data) if file==tests/'fixture.py' else data
    with patch.object(Path,'read_text',read):
        runpy.run_path(str(path),run_name='__main__')

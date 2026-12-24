"""Recompose only a RAM init and fresh identity. H0, no runner calls.

From this worktree root, with TMPDIR in private scratch, on a fresh
workspace with retained donors run model.sh once, then for each trial use
build.py NAME board, vm and loader (one command per stage). Serialize loader
tests too. Run vm.sh NAME loader and then build.py NAME pack (includes audit).
Run checks.py previous for the pair and checks.py NAME for isolated import.
Use vm.sh NAME MODE trial-TAG for each unique virtual run, then checks.py
trace NAME TAG. Both use normal. Also test restart1 silent/stuck and stall1
invalid/offline/late. For the timing control, build.py restart1 repro instead
of vm, then vm.sh restart1 repro trial-control. Use restart2 normal trial-lag
and offline trial-unreachable. Before cleanup run tests/s22plus_restart2_wifi.py
with a new private scratch subdirectory. It shares vm.sh's VM lock.
"""
from compression import zstd
import gzip
import hmac
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

from render import HERE,render
from wifi import station
sys.path.insert(0,str(HERE.parents[2]/'mainline/kernel73_h0/s22'))
import server573 as base
from server573 import s,check,read,publish,pin,REF,PRIVATE,FINAL,OPS,ENROLL

HOME=PRIVATE/'scratch/restart-trials'
DONOR=PRIVATE/'outputs/server5-73'
VM=REF/'capped/vm-short'
AP='67ae065c4cac6323836606dfbd4f7180b7b7523b27633a2a2608cbae0ad6b6b6'
SHORT='419ff055852f56b3dee528086d2cecc564e7c4f84953cbdf56849e62c2e31434'
DURATION=300


def prepare(name,vm,only_compile=False,repro=False):
    check('config',s.sha(REF/'kernel-build/.config'),base.CONFIG)
    check('Image',s.sha(REF/'Image'),base.IMAGE)
    check('DTB',s.sha(REF/'dtb'),base.DT)
    cfg=(REF/'kernel-build/.config').read_text()
    for feature in ('SCSI_UFSHCD','BLK_DEV_SD','USB_STORAGE','BLK_DEV_NVME'):
        check(feature,f'# CONFIG_{feature} is not set' in cfg)
    w=s.WORK
    src=VM if vm else FINAL
    out=w/('vm-trial' if vm else 'capped/board-final')
    out.mkdir(parents=True,exist_ok=True)
    for f in src.iterdir():
        if f.suffix in ('.c','.inc','.h'):
            shutil.copyfile(f,out/f.name)
    flags=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'] if vm else []
    # Verify that the archived source really produces the physical parent.
    if not vm:
        s.base.compile_init(out,21600,[])
        check('parent_init',s.sha(out/'init'),base.S5_INIT)
    render(out,vm,name=='stall1',name=='restart2')
    s.base.compile_init(out,DURATION,flags)
    info=sp.check_output(['file',out/'init'],text=True)
    check('static_aarch64','ARM aarch64' in info and 'statically linked' in info)
    print(info.strip())
    if only_compile:
        return
    def wifi(ram):
        if name=='restart2' or (vm and repro):
            data,*meta=ram['network/station']
            ram['network/station']=(station(data.decode(),vm).encode(),*meta)
    if vm:
        check('fixture',s.sha(src/s.INITRD),SHORT)
        data=zstd.decompress((src/s.INITRD).read_bytes())
        ram=s.sk.unpack(gzip.compress(data,mtime=0))
        shutil.copytree(src/'keys',out/'keys')
        reg=HOME/'prep/src/lab/model/g0q_wdt_lifecycle.ko'
        base.watch.check(reg,'7.3.11-g0q-ram-h0')
        check('model_old',ram['reg.ko'][0]==(REF/'vm-modules'/reg.name).read_bytes())
        ram['reg.ko']=(reg.read_bytes(),*ram['reg.ko'][1:])
        wifi(ram)
        ram.pop('fault.sh',None)
        ram[OPS]=((REF/'model/operator.pub').read_bytes(),*ram[OPS][1:])
        ram['init']=((out/'init').read_bytes(),*ram['init'][1:])
        raw=gzip.decompress(s.sk.archive(ram))
        (out/s.INITRD).write_bytes(zstd.compress(raw,level=5))
        check('vm_readback',s.base.unpack_initrd(out/s.INITRD)==raw)
        (out/'public.sha256').write_text(s.sha(out/s.INITRD))
        return
    check('server573',s.sha(DONOR/'AP.tar.md5'),AP)
    ram,_=base.extract(DONOR)
    check('parent',base.index(ram)==read(FINAL.parents[1]/'planned.json'))
    check('operator_key',bool(ram[OPS][0]))
    wifi(ram)
    keys=w/'station'
    s.three.credentials(keys)
    for k in s.three.REPLACED:
        data=(keys/Path(k).name).read_bytes()
        check('fresh_'+k,data!=ram[k][0])
        ram[k]=(data,*ram[k][1:])
    ram[ENROLL]=(hmac.digest(ram['wifi.key'][0],base.server5_keys.TAG,'sha256'),*ram[ENROLL][1:])
    ram['init']=((out/'init').read_bytes(),*ram['init'][1:])
    check('client_private',all((keys/'client.key').read_bytes() not in v[0] for v in ram.values()))
    (w/'board-client.pub').write_bytes(ram['debian/etc/ssh/lab.pub'][0])
    value=read(DONOR/'delivery.json')
    value.update(duration=DURATION,credentials={k:pin(keys/k) for k in value['credentials']},
                 wifi_key=pin(keys/'wifi.key'),binding=pin(keys/'binding'))
    publish(w/'delivery.json',value)
    publish(w/'planned.json',base.index(ram))
    shutil.copyfile(REF/'Image',w/'Image')
    shutil.copytree(REF/'kernel-build',w/'kernel-build')
    (w/'overlay').mkdir()
    shutil.copyfile(REF/'dtb',w/'overlay/merged.dtb')
    s.prev.emit(out,ram,ram['identity/binding'][0])
    publish(w/'built.json',dict(init=s.sha(out/'init'),archive=s.sha(out/s.INITRD),seconds=DURATION))


def audit():
    ram,meta=base.extract(s.DEST)
    check('AP_index',base.index(ram)==read(s.WORK/'planned.json'))
    changes=base.delta(read(FINAL.parents[1]/'planned.json'),base.index(ram))
    expected={'init',ENROLL}|s.three.REPLACED
    if s.DEST.name=='restart2':
        expected.add('network/station')
        original,_=base.extract(DONOR)
        check('station_script',ram['network/station'][0]==station(original['network/station'][0].decode(),False).encode())
    check('changed',changes,dict(added=[],removed=[],changed=sorted(expected)))
    print('archive PASS',meta['members'],meta['loader_bytes'],changes['changed'])
    value=read(s.DEST/'delivery.json')
    check('duration',value['duration'],DURATION)
    check('study',value['study'],'BV2-'+s.DEST.name.upper())
    check('member',value['member']['name'],'boot.img.lz4')


def main(name,action):
    os.umask(0o077)
    check('trial',name in ('restart1','stall1','restart2'))
    s.paths(name)
    s.four.CONFIG=base.CONFIG
    if action in ('board','vm','compile','compile-vm'):
        prepare(name,action.endswith('vm'),action.startswith('compile'))
    elif action=='repro':
        check('control',name,'restart1')
        prepare(name,True,repro=True)
    elif action=='loader':
        s.loader()
    elif action=='pack':
        import package,delivery
        package.pack()
        delivery.create(s.WORK/'capped/board-final',s.WORK/'carrier/package',s.DEST,'BV2-'+name.upper())
        audit()
    elif action=='audit':
        audit()
    else:
        raise ValueError('check=action value=unknown limit=build_actions')


if __name__=='__main__':
    main(*sys.argv[1:])

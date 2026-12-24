"""Rehouse the closed cold-b reader. No lease, writer, nonce creation or replay."""
from paths73 import SRC,OLD,PRIVATE,OUT,check,pins,digest
from compression import zstd
import gzip
from pathlib import Path
import shutil
import subprocess as sp
import sys
import s1
from scripts.lab.build_inputs import resolve,materialize
from s22plus_autonomous_inspect_v1 import unpack_boot
from s22plus_native_records_v3 import pin,publish,read

W=PRIVATE/'scratch/ufs73-cold'
DEST=PRIVATE/'outputs/diskroot-cold73'
PREVIOUS=OLD/'outputs/diskroot-coldb'
AP='85cc9bcf345360efc660bd4714349f243a72b2f7575bbb38946dd8879f39ccc6'
INIT='a1c139a07519d26011e59c2c827af2c643e6d2800bdc6d58528864c602c0325b'
BOARD=W/'board-final'
MODULES={'reg.ko':'kbuild/g0q_wdt_lifecycle.ko','driver.ko':'kbuild/gunyah_wdt.ko',
         'sd_mod.ko':'sd_mod.ko','g0q_ml030.ko':'cold.ko'}


def original():
    check('cold_AP',digest(PREVIOUS/'AP.tar.md5'),AP)
    check('delivery',digest(PREVIOUS/'delivery.json'),
          '90d34d154ca553dac3d3bf710db2ba5ce80c4879f5f72b57a52d1fba990a45b2')
    obj=unpack_boot((PREVIOUS/'AP.tar.md5').read_bytes())
    check('boot',obj['image_sha256'],digest(PREVIOUS/'boot.img'))
    blob=obj['kernel']
    check('dtb',blob.count((OUT/'dtb').read_bytes()),1)
    stream=zstd.ZstdDecompressor()
    raw=stream.decompress(blob[blob.index(bytes.fromhex('28b52ffd')):])
    check('cpio',stream.eof,True)
    ram=s1.sk.unpack(gzip.compress(raw,mtime=0))
    check('original_init',
          ram['init'][0]==(OLD/'diskroot3/cold/board-final/init').read_bytes(),True)
    check('cold_init',digest(OLD/'diskroot3/cold/board-final/init'),INIT)
    check('map',ram['l2.gpt'][0]==s1.pair(),True)
    check('uuid',ram['l2.uuid'][0]==(PRIVATE/'l2ro/uuid').read_bytes(),True)
    check('existing_nonce',ram['nonce'][0]==(PRIVATE/'diskroot3/nonce').read_bytes(),True)
    return ram


def build():
    W.mkdir(exist_ok=True)
    BOARD.mkdir(exist_ok=True)
    check('armed',s1.INITRD,'init.cpio.zst')
    ram=original()
    shutil.copyfile(OLD/'diskroot3/cold/board-final/init',BOARD/'init')
    for k in ('transport','board-client.pub'):
        shutil.copyfile(s1.WORK/k,W/k)
    for k in ('dtb','Image'):
        shutil.copyfile(OUT/k,W/k)
    for k in ('.config','include/config/kernel.release'):
        d=W/'kernel-build'/k
        d.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(OUT/k,d)
    keys=W/'keys'
    s1.prev.credentials(keys)
    value=read(PREVIOUS/'delivery.json')
    check('duration',value['duration'],1800)
    check('storage','storage' in value,False)
    value.update(credentials={k:pin(keys/k) for k in value['credentials']},wifi_key=pin(keys/'wifi.key'))
    publish(W/'delivery.json',value)
    modules={k for k in ram if k.endswith('.ko')}
    for k in modules|s1.s.three.REPLACED:
        f=OUT/MODULES.get(k,'kbuild/'+Path(k).name) if k in modules else keys/Path(k).name
        check('renew '+k,f.read_bytes()!=ram[k][0],True)
        ram[k]=(f.read_bytes(),*ram[k][1:])
    check('cold_ko_count',len(modules),15)
    check('no_client_secret',any((keys/'client.key').read_bytes() in x[0] for x in ram.values()),False)
    check('no_window',b'__param_window' in ram['g0q_ml030.ko'][0],False)
    check('no_lease','slot.key' in ram,False)
    sp.run(['file',BOARD/'init'],check=True)
    s1.prev.emit(BOARD,ram,(keys/'binding').read_bytes())
    check('readback',s1.sk.unpack((BOARD/'init.cpio.gz').read_bytes())==ram,True)


def prepare():
    for name,target in [('s22-dt','build-inputs/dt'),('s22-pack','.'),('s22-ram','scratch/ram30')]:
        materialize(resolve(name),PRIVATE/target)
    armed=resolve('s22-armed')
    s1.s.ARM.mkdir(exist_ok=True,parents=True)
    for tree in ('dtb','rdx.dtb'):
        shutil.copyfile(armed/tree,s1.s.ARM/tree)
    (W/'support').symlink_to(s1.s.RAM/'support',target_is_directory=True)


def package(action):
    import package_s1 as pkg
    import delivery
    pkg.WORK=delivery.WORK=W
    pkg.BOARD=BOARD
    pkg.DEST=DEST
    pkg.dest=W/'carrier'
    pkg.KERNEL=digest(OUT/'Image')
    pkg.s.CONFIG=digest(OUT/'.config')
    delivery.LEAN=W/'lean'
    delivery.READERS=SRC/'scripts/revalidation'
    sys.path[:0]=[str(W/'support/python-deps')]
    if action=='loader':
        pkg.loader()
    elif action=='package':
        pkg.package()
    else:
        raise ValueError(action)


if __name__=='__main__':
    pins()
    for step in sys.argv[1:]:
        if step=='board':build()
        elif step=='prepare':prepare()
        else:package(step)

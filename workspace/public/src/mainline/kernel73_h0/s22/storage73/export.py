"""Private contents of the version-specific pin set. Never open a write lease."""
from paths73 import X,OUT,PRIVATE,HERE,check,digest
from modules import COMMON,fingerprint
import json
import re
import shutil
import subprocess as sp
import sys
import zlib

sys.path.insert(0,str(HERE.parent))
import watch

OBJ=X/'obj'
TREE='5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb'


def closure(modules):
    symbols={row.split()[1] for row in (OBJ/'vmlinux.symvers').read_text().splitlines()}
    needs=set()
    for path in modules:
        check(path.name+' ELF','ARM aarch64' in sp.check_output(['file',path],text=True),True)
        abi=sp.check_output(['modinfo','-F','vermagic',path],text=True).split()[0]
        check(path.name+' vermagic',abi,release)
        for row in sp.check_output(['aarch64-linux-gnu-nm',path],text=True).splitlines():
            fields=row.split()
            if fields[0]=='U':
                needs.add(fields[-1])
            if fields[-1].startswith('__ksymtab_'):
                symbols.add(fields[-1][10:])
    check('undefined',sorted(needs-symbols),[])
    print('closure',len(modules),len(needs))


def emit(path,name):
    dest=OUT/name
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(path,dest)


def collect():
    global release
    release=(OBJ/'include/config/kernel.release').read_text().strip()
    check('release',release,'7.3.11-g0q-ram-h0')
    cfg=(OBJ/'.config').read_bytes()
    raw=(OBJ/'arch/arm64/boot/Image').read_bytes()
    check('IKCONFIG',zlib.decompress(raw[raw.index(b'IKCFG_ST')+8:],31)==cfg,True)
    for key in ('CFS_BANDWIDTH','NFT_CONNLIMIT','JBD2','EXT4_FS'):
        check(key,'CONFIG_'+key+'=y' in cfg.decode().splitlines(),True)
    check('external_only',re.findall(rb'^CONFIG_(?:SCSI_UFSHCD|BLK_DEV_SD)=y$',cfg,re.M),[])
    tree=PRIVATE/'diskroot/dtb'
    check('base_dtb',digest(tree),TREE)
    OUT.mkdir()
    emit(tree,'dtb')
    emit(OBJ/'arch/arm64/boot/Image','Image')
    for name in ('.config','System.map','include/config/kernel.release'):
        emit(OBJ/name,name)
    for name in ('board','pci','cold'):
        path=X/name/'g0q_ml030.ko'
        syms=sp.check_output(['aarch64-linux-gnu-nm',path])
        for key in (b'__param_window',b's2_hold_ro'):
            check(name+' '+key.decode(),key in syms,name!='cold')
        check(name+' handoff',b'__param_handoff_partition' in syms,name!='pci')
        check(name+' PCI',b'ufshcd_pci_probe' in syms,name=='pci')
        check(name+' fixture',b'fixture %u %u' in path.read_bytes(),name=='pci')
        emit(path,'cold.ko' if name=='cold' else 'modules/'+name+'.ko')
    for name in COMMON:
        check('policy '+name,digest(X/'board'/name),digest(X/'pci'/name))
        emit(X/'board'/name,'gate/'+name)
    emit(X/'board/overlay-data.h','gate/overlay-data.h')
    emit(X/'sd/sd_mod.ko','sd_mod.ko')
    emit(X/'watchdog/i6300esb.ko','vm/i6300esb.ko')
    for mod in OBJ.rglob('*.ko'):
        group='modules' if mod.stem in ('nf_nat','nft_nat','nft_chain_nat','nft_masq') else (
              'vm' if mod.stem in ('bridge','llc','stp') else 'kbuild')
        emit(mod,group+'/'+mod.name)
    for mod in (X/'src/lab').glob('*/*.ko'):
        emit(mod,'kbuild/'+mod.name)
    watch.check(OUT/'kbuild/g0q_wdt_lifecycle.ko',release)
    common=list((OUT/'kbuild').glob('*.ko'))
    nat=list((OUT/'modules').glob('nf*.ko'))
    closure(common+[OUT/'cold.ko',OUT/'sd_mod.ko'])
    closure(common+nat+[OUT/'sd_mod.ko',OUT/'modules/board.ko'])
    closure(list((OUT/'vm').glob('*.ko'))+nat+[
            OUT/'modules/pci.ko',OUT/'sd_mod.ko',OUT/'kbuild/nft_limit.ko',OUT/'kbuild/veth.ko'])
    for role in ('board','cold','pci','sd'):
        print('source',role,fingerprint(X/role))
    pins={p.relative_to(OUT).as_posix():digest(p) for p in sorted(OUT.rglob('*')) if p.is_file()}
    (OUT/'pins.json').write_text(json.dumps(pins,indent=2)+'\n')
    print('pins',digest(OUT/'pins.json'))


if __name__=='__main__':
    collect()

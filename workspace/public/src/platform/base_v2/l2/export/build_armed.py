"""H0 only. Reproduce the armed station first, then add its optional L2 worker."""
import gzip
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

from build_export import HERE, WORK as OLD, keys, only, payload, reader, require, ro, server, sha, sk

WORK = OLD.parent/'l2armed'
SOURCE = ro.LAB.parent/'android-native-init-lab-earlywdt/workspace/private/outputs/s22plus-armed-finish-h0-20261223'
KERNEL = 'ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591'
UFS = '14bfe4850916104c9002164b6873b2e8c6a0c6fa76d13613de7e8b3fad11d84c'
BASE = '84c537fbd41ccca08d8dec41713e204485d974f89b16397a4113c0a704ffc8b1'
FLAGS = ['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM']


def inputs(folder, virtual):
    src=SOURCE/('vm2' if virtual else 'board')
    archive=src/('init.cpio.gz' if virtual else 'loader/source/blob/ramdisk')
    require(sha(archive)==('ee7deca23b8c1d3240e76b8870c073200df2994ffe75ed413d3a693cf8552c97'
                            if virtual else BASE), 'armed archive')
    ram=sk.unpack(archive.read_bytes())
    if virtual:
        files=[f.name for f in src.iterdir() if f.suffix in ('.c','.h','.inc')]
    else:
        require(sha(src/'build.json')=='8519428010f5a7c7b5549d1a40604865bc48b708ee5d160cdab5e74e07d7a14f',
                'armed provenance')
        files=ro.read(src/'build.json')['generated']
        require(all(sha(src/name)==digest for name,digest in files.items()),'armed source drift')
    for name in files:
        shutil.copyfile(src/name,folder/name)
    ro.compile_init(folder,300 if virtual else 1800,[*FLAGS,f'-fmacro-prefix-map={folder}={src}'] if virtual else [])
    require((folder/'init').read_bytes()==ram['init'][0],'armed donor reproduction')
    if virtual:
        shutil.copytree(src/'keys',folder/'keys',dirs_exist_ok=True)
        for name in ('station_lab.py','Image'):
            shutil.copyfile(src/name,folder/name)
        require(sha(folder/'Image')==KERNEL and
                sha(folder/'station_lab.py')=='fcc7dc70f7ea5628da368c12f00b83ede935b49c70f6e3c95c6de06b00c20949',
                'VM harness or kernel')
        # Keep the watchdog harness instrumentation separate from the reader.
        (folder/'observe.inc').rename(folder/'wdt_observe.inc')
        init=folder/'init.c'
        init.write_text(only(init.read_text(),'#include "observe.inc"','#include "wdt_observe.inc"'))
    return ram


def overlay(folder, virtual):
    require(sha(ro.BOARD/'identity.inc')=='f00ee61e2d8024605738f24e6764dac38b2d4f07788096196cb1fb99963fab00',
            'identity predicate')
    shutil.copyfile(ro.BOARD/'identity.inc',folder/'identity.inc')
    reader(folder)
    shutil.copyfile(HERE/'deferred.inc',folder/'deferred.inc')
    live=folder/'board_live.inc'
    c=only(live.read_text(),'static int sk02(void)',
           '#include "observe.inc"\n#include "serve.inc"\nstatic int sk02(void)')
    live.write_text(only(c,'pid_t battery=fork();','''/* Still before take_watchdog. No storage dependency for service. */
    pid_t exporter=fork();
    if(!exporter)export_once(parent,addr);
    if(exporter<0)acm_note("export-fork",errno);
    pid_t battery=fork();'''))
    if virtual:
        # Only in the diskless station VM. "refuse" runs the actual board .ko
        # against virt. The other faults block the module or its counter read.
        p=folder/'observe.inc'
        c=only(p.read_text(),'int mod=open(','''if(!strcmp(vm_mode,"silent"))for(;;)pause();
    int mod=open(''')
        p.write_text(only(c,'if(!ro_counts(&r)){','''if(!strcmp(vm_mode,"hung"))for(;;)pause();
    if(!ro_counts(&r)){'''))
        p=folder/'boot.inc'
        p.write_text(only(p.read_text(),'int saved = errno;', '''int saved = errno;
    dprintf(2,"STEP %s=%d\\n",stage,value);'''))


def build(virtual,full=False):
    folder=WORK/('full-vm' if full else 'station-vm' if virtual else 'board')
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    ram=inputs(folder,virtual)
    overlay(folder,virtual)
    seconds=60 if virtual and not full else 1800
    cmd=ro.compile_init(folder,seconds,['-DL2_DEFERRED',*(FLAGS if virtual else [])])
    require(sha(ro.WORK/'kernel')==KERNEL and sha(ro.MOD/'g0q_ml030.ko')==UFS,'media driver or kernel')
    require(sha(ro.BOARD/'init.cpio.gz')=='0bca6a0832daa1b8e335c5268acf1ab2c5cc376279cb6c446af03e73ad373753',
            'media pins')
    old=sk.unpack((ro.BOARD/'init.cpio.gz').read_bytes())
    for name in ('l2.gpt','l2.uuid','g0q_ml030.ko'):
        require(name not in ram,'reader collision')
        ram[name]=old[name]
    require(ram['g0q_ml030.ko'][0]==(ro.MOD/'g0q_ml030.ko').read_bytes(),'wrong guarded module')
    ram['init']=((folder/'init').read_bytes(),*ram['init'][1:])
    nft=ram['l1.nft'][0]
    for port in (47649,2222):
        nft=only(nft,f'{port}, 8080'.encode(),f'{port}, 8080, 47650'.encode())
    ram['l1.nft']=(nft,*ram['l1.nft'][1:])
    if not virtual:
        if not (WORK/'keys').exists():
            keys(WORK/'keys')
        for name in ('binding','wifi.key'):
            f=WORK/'keys'/name
            if not f.exists():
                f.write_bytes(os.urandom(32))
            dest='identity/binding' if name=='binding' else name
            require(f.stat().st_size==32 and f.read_bytes()!=ram[dest][0],'new station identity')
            ram[dest]=(f.read_bytes(),*ram[dest][1:])
        server('listen', WORK)
        extra=payload(WORK/'keys','listen',WORK)
        require(not ram.keys() & extra.keys(),'export collision')
        ram.update(extra)
    image=folder/'init.cpio.gz'
    image.write_bytes(sk.archive(ram))
    if virtual:
        sk.publish(folder/'build-sk02.json',dict(vm=True,credentials='PUBLIC_VM',duration=seconds,
                   armed_finish=True,kernel=KERNEL,archive=sha(image),command=cmd,
                   sources=[sk.pin(folder/'station_lab.py')],authority=False,device_actions=0))
    else:
        raw=gzip.decompress(image.read_bytes())
        packed=folder/'init.cpio.zst'
        packed.write_bytes(sp.check_output(['zstd','-19','-T2','--check',f'--stream-size={len(raw)}','-c'],input=raw))
        require(sp.check_output(['zstd','-dc',packed])==raw and packed.stat().st_size<=16786113,
                'initramfs round trip or armed envelope')
        print('zstd',packed.stat().st_size,sha(packed))
    print('ARM64',sha(folder/'init'),len(ram),'entries',len(gzip.decompress(image.read_bytes())))


if __name__=='__main__':
    os.umask(0o077)
    require(sys.argv[1:] in (['board'],['vm'],['full']),'use board, vm or full')
    build(sys.argv[1]!='board',sys.argv[1]=='full')

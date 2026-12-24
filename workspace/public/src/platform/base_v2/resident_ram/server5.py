"""Private H0 build. Preserve run 22's kernel, DT, driver and station transport."""
import argparse
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import zlib

import server4 as four
from server4 import ARM, HERE, INITRD, RAM, base, first, prev, require, sha, sk, three
from server5_modules import modules
import server4_thermal

from scripts.lab.build_inputs import local_receipt, prepare as prepare_inputs

SOURCE = four.DEST
PRIVATE = RAM.parents[1]
HOST = PRIVATE/'keys-server/s22'
OPERATORS = first.MAIN/'workspace/private/keys-operator/authorized_keys'


def paths(name):
    global WORK, DEST
    WORK = four.WORK = three.WORK = prev.WORK = first.WORK = base.WORK = RAM.with_name(name)
    four.KERNEL = WORK/'kernel-build'
    DEST = first.DEST = SOURCE.with_name(name)
    WORK.mkdir(parents=True, exist_ok=True)
    os.environ.update(TMPDIR=str(WORK),DEBUGINFOD_URLS='',GIT_OPTIONAL_LOCKS='0')
    # Prepare and pack run in separate processes. Pin both to this
    # worktree's reader and six-hour study rules.
    import delivery
    delivery.READERS=base.SRC/'scripts/revalidation'


def hostkey(path):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not path.exists():
        require(not path.with_suffix('.pub').exists(),'incomplete host identity')
        sp.run(['ssh-keygen','-q','-t','ed25519','-C','ram-host','-N','','-f',path],check=True)
    require(path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o777 == 0o600
            and path.stat().st_uid==os.getuid() and path.stat().st_nlink==1
            and sp.check_output(['ssh-keygen','-y','-P','','-f',path]).split()[:2]
            ==path.with_suffix('.pub').read_bytes().split()[:2],'private host identity changed')


def prepare(seconds):
    inputs = prepare_inputs('server5')
    source = inputs['s22-server4']
    first.prepare()
    (WORK/'delivery.json').rename(WORK/'template.json')
    require(sha(source/'boot.img')=='6590207f61f07771499dd6c0e59adaaad8929f4263b5a05a0502e4a717dc307c'
            and sha(source/'delivery.json')=='28e4873964230ce98229c5fface8490e1d239df8d011e7e669c6adec9b0910e8',
            'server4 donor')
    boot=(source/'boot.img').read_bytes()
    off=boot.index(bytes.fromhex('28b52ffd'))
    kernel=four.KERNEL
    for p in ('arch/arm64/boot','include/config'):
        (kernel/p).mkdir(parents=True)
    data=boot[off-44453888:off-144896]
    image=kernel/'arch/arm64/boot/Image'
    image.write_bytes(data)
    require(sha(image)=='13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62','Image')
    (kernel/'.config').write_bytes(zlib.decompress(data[data.index(b'IKCFG_ST')+8:],31))
    release='include/config/kernel.release'
    shutil.copyfile(RAM/'kernel-build'/release,kernel/release)
    four.image()
    tree=WORK/'overlay/merged.dtb'
    tree.parent.mkdir()
    tree.write_bytes(boot[off-143360:off-655])
    require(sha(tree)=='5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb','DT')
    raw=boot[off:off+21093516]
    require(hashlib.sha256(raw).hexdigest()=='ab45e1e91f2f5898de152c24a0b366175fe0dad12f3c9cbe33fed09350e02118',
            'resident archive')
    (WORK/'donor.gz').write_bytes(gzip.compress(sp.check_output(['zstd','-dc'],input=raw),mtime=0))
    keys=WORK/'station'
    three.credentials(keys)
    old=prev.read(source/'delivery.json')
    old['lan_identity'] = local_receipt(old['lan_identity'], source/'lan_identity')
    old.update(credentials={k:prev.pin(keys/k) for k in old['credentials']},
               wifi_key=prev.pin(keys/'wifi.key'),binding=prev.pin(keys/'binding'),duration=seconds)
    prev.publish(WORK/'delivery.json',old)
    hostkey(HOST)
    hostkey(WORK/'model/host')
    hostkey(WORK/'model/operator')
    modules(WORK/'kbuild',seconds)
    from server5_tools import extract
    extract(WORK/'tools')
    print('prepared',seconds,flush=True)


def build(case):
    import server5_init
    import server5_root
    from server5_keys import parse
    board=case=='board'
    seconds=prev.read(WORK/'delivery.json')['duration'] if board else (3600 if case=='long' else 300)
    name='board-final' if board else 'vm-'+case
    out=WORK/'capped'/name
    server4_thermal.compile_case('board-final' if board else 'vm-long',target=out)
    if board:
        ram=sk.unpack((WORK/'donor.gz').read_bytes())
        require(sha(out/'init')=='1bb148c0c828d3cb034b7d1e5a10ae7eef794018123da77485aa4151765305b3'
                and ram['init'][0]==(out/'init').read_bytes(),'donor init')
        for k in three.REPLACED:
            ram[k]=((WORK/'station'/Path(k).name).read_bytes(),*ram[k][1:])
        ram['pc-power/pc_service_power.ko']=((WORK/'kbuild/pc_service_power.ko').read_bytes(),
                                            *ram['pc-power/pc_service_power.ko'][1:])
        operators=parse(OPERATORS.read_bytes() if OPERATORS.exists() else b'')
        secret=HOST
    else:
        src=ARM/'vm-final'
        require(sha(src/INITRD)==first.INPUT['vm'] and
                base.unpack_initrd(src/INITRD)==gzip.decompress((src/'init.cpio.gz').read_bytes()),'VM donor')
        ram=sk.unpack((src/'init.cpio.gz').read_bytes())
        shutil.copytree(src/'keys',out/'keys')
        (out/'keys/binding').write_bytes(os.urandom(32))
        ram['identity/binding']=((out/'keys/binding').read_bytes(),*ram['identity/binding'][1:])
        first.overlay(ram,out)
        donor=sk.unpack((WORK/'donor.gz').read_bytes())
        (WORK/'memlat').write_bytes(donor['debian/usr/bin/memlat'][0])
        prev.add_tool(ram)
        for path in ('network/modules/brcmfmac.ko',):
            ram[path]=donor[path]
        secret=WORK/'model/host'
        operators=b'' if case=='short' else parse((WORK/'model/operator.pub').read_bytes())
    if not board and sha(WORK/'Image')==server4_thermal.HEAT_KERNEL:
        server4_thermal.upgrade(out)
    server5_init.render(out,seconds,case)
    server5_root.overlay(ram,out,WORK,secret,operators,case)
    ram['init']=((out/'init').read_bytes(),*ram['init'][1:])
    if board:
        require(all((WORK/'station/client.key').read_bytes() not in row[0] for row in ram.values()),
                'client key in archive')
        prev.emit(out,ram,ram['identity/binding'][0])
        prev.publish(WORK/'built.json',dict(init=sha(out/'init'),archive=sha(out/INITRD),seconds=seconds))
    else:
        raw=gzip.decompress(sk.archive(ram))
        (out/INITRD).write_bytes(sp.check_output(['zstd','-T1','-6','-c'],input=raw))
        require(base.unpack_initrd(out/INITRD)==raw,'VM archive')
        (out/'public.sha256').write_text(sha(out/INITRD))
    print('built',name,seconds,sha(out/INITRD),flush=True)


def loader():
    built=prev.read(WORK/'built.json')
    require(sha(WORK/'capped/board-final'/INITRD)==built['archive'],'unbound archive')
    four.loader(init_sha=built['init'])


def pack():
    import package
    import delivery
    package.pack()
    seconds=prev.read(WORK/'built.json')['seconds']
    require(seconds==prev.read(WORK/'delivery.json')['duration'],'duration mismatch')
    delivery.create(WORK/'capped/board-final',WORK/'carrier/package',DEST,f'BV2-SERVER5-{seconds//3600}H')


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','board','long','short','home','floor','loader','pack'])
    p.add_argument('--hours',type=int,choices=range(1,13),default=6)
    p.add_argument('--name',default='server5')
    args=p.parse_args()
    import re
    require(re.fullmatch(r'server5(?:-[a-z0-9]+)?',args.name),'invalid output name')
    paths(args.name)
    if args.action=='prepare':
        prepare(args.hours*3600)
    elif args.action=='loader':
        loader()
    elif args.action=='pack':
        pack()
    else:
        build(args.action)

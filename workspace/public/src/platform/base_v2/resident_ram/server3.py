"""Offline server3. Reuse the server2 delivery and both armed model fixtures."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zlib

import server2 as prev
from server2 import (ARM, HERE, INITRD, RAM, U, base, credentials, first,
                     pin, publish, read, require, sha, sk)

SOURCE = prev.DEST
WORK = prev.WORK = first.WORK = base.WORK = RAM.with_name('server3')
DEST = first.DEST = SOURCE.with_name('server3')
KERNEL = WORK/'kernel-build'
BOARD = '87390e49c58c08a6bd6f81d324a01f562272b59c8013098855ee72c3d3b30f83'
MEMLAT = '4c94645cea108906ad537f1624d0c8d805e7eea449eade6be58b09bfe9be2cc3'
REPLACED = {'wifi.key','identity/binding','identity/client.crt','identity/server.key','identity/server.crt'}


def donor():
    src = SOURCE/'boot.img'
    require(sha(src)=='0daf748b8d2edf448ceecfe69da2a8c01f1ff0bbe74b110456c3bb76fe87db8e'
            and sha(SOURCE/'delivery.json')=='9bd14199b72f9521383b1edcbc1a4e907bda8823fbd03f6e858dc9b2ed53c8e5',
            'wrong server2')
    boot = src.read_bytes()
    magic = bytes.fromhex('28b52ffd')
    require(boot.count(magic)==1 and boot.count((WORK/'dtb').read_bytes())==1
            and boot.count((ARM/'Image').read_bytes())==1,'wrong donor members')
    start = boot.index(magic)
    archive = boot[start:start+21090913]
    require(hashlib.sha256(archive).hexdigest()==BOARD,'wrong server2 cpio')
    raw = sp.check_output(['zstd','-dc'],input=archive)
    return sk.unpack(gzip.compress(raw,mtime=0))


def build():
    first.prepare()
    (WORK/'delivery.json').rename(WORK/'template.json')
    (WORK/'Image').unlink()  # preparation copied the old Image
    board = donor()
    (WORK/'memlat').write_bytes(board['debian/usr/bin/memlat'][0])
    require(sha(WORK/'memlat')==MEMLAT,'memlat drift')
    for name, folder, digest in [('vm-short','vm-blocked',prev.SHORT),
                                 ('vm-long','vm-final',first.INPUT['vm'])]:
        src, out = ARM/folder, WORK/name
        require(sha(src/INITRD)==digest and
                base.unpack_initrd(src/INITRD)==gzip.decompress((src/'init.cpio.gz').read_bytes()),'VM donor')
        vm = sk.unpack((src/'init.cpio.gz').read_bytes())
        out.mkdir()
        for member in ('board.inc','peer_constants.h'):
            shutil.copyfile(src/member,out/member)
        shutil.copytree(src/'keys',out/'keys')
        first.overlay(vm,out)
        prev.add_tool(vm)
        delta = {k for k in board.keys() | vm.keys() if k.startswith('debian/') and board.get(k)!=vm.get(k)}
        require(delta=={'debian/'+U+'resident-'+x+'.service' for x in ('keys','ssh','http')},'Debian drift')
        for k in delta:
            data,*meta = board[k]
            require((data.replace(b'StandardError=journal',b'StandardError=tty\nTTYPath=/dev/ttyAMA0'),*meta)
                    ==vm[k],'VM service changed')
        stamp = os.urandom(32)
        (out/'keys/binding').write_bytes(stamp)
        prev.emit(out,vm,stamp)

    original = dict(board)
    keys = WORK/'station'
    credentials(keys)
    for k in REPLACED:
        board[k] = ((keys/Path(k).name).read_bytes(),*board[k][1:])
    old = read(SOURCE/'delivery.json')
    old.update(credentials={k:pin(keys/k) for k in old['credentials']},
               wifi_key=pin(keys/'wifi.key'), binding=pin(keys/'binding'))
    publish(WORK/'delivery.json',old)
    dest = WORK/'board-final'
    prev.emit(dest,board,(keys/'binding').read_bytes())
    final = sk.unpack((dest/'init.cpio.gz').read_bytes())
    require(final.keys()==original.keys() and {k for k in original if original[k]!=final[k]}==REPLACED
            and all((keys/'client.key').read_bytes() not in row[0] for row in final.values()),'archive drift')
    print(len(final),'entries compared, only five station replacements')


def image():
    src = KERNEL/'arch/arm64/boot/Image'
    data = src.read_bytes()
    cfg = zlib.decompress(data[data.index(b'IKCFG_ST')+8:],31)
    require(cfg==(RAM/'kernel-build/.config').read_bytes() and
            b'llcc_req=' in data and b'mccc_period_ps=' in data,'kernel features')
    require((KERNEL/'include/config/kernel.release').read_bytes()==
            (RAM/'kernel-build/include/config/kernel.release').read_bytes(),'module ABI')
    for obj in ['drivers/interconnect/core','drivers/usb/gadget/function/f_ncm']:
        require((KERNEL/(obj+'.o')).stat().st_size>0,'missing object')
    shutil.copyfile(src,WORK/'Image')
    print('Image',len(data),sha(src),flush=True)


def loader():
    require(sha(WORK/'Image')==sha(KERNEL/'arch/arm64/boot/Image'),'Image drift')
    # The existing B loader checks its kernel tree, transport and tools under
    # one root. Keep its original support and board inputs read-only.
    p = WORK/'support'
    if not p.exists():
        p.symlink_to(RAM/'support')
    require(p.resolve()==(RAM/'support').resolve(),'loader input mismatch')
    # The pin reader requires a direct path for the station transport.
    (WORK/'board').mkdir(exist_ok=True)
    transport = WORK/'board/transport'
    if not transport.exists():
        shutil.copyfile(RAM/'board/transport',transport)
    require(sha(transport)==sha(RAM/'board/transport'),'transport changed')
    first.RAM = WORK
    first.loader()


if __name__=='__main__':
    os.umask(0o077)
    WORK.mkdir(mode=0o700,exist_ok=True)
    os.environ.update(TMPDIR=str(WORK),GIT_OPTIONAL_LOCKS='0',DEBUGINFOD_URLS='')
    {'build':build, 'image':image, 'loader':loader, 'pack':first.pack}[sys.argv[1]]()

"""Offline g0q server4. Keep the complete server3 archive and freshen station identity."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zlib

import server3 as three
from server3 import ARM, HERE, INITRD, RAM, base, first, pin, prev, publish, require, sha, sk

SOURCE = three.SOURCE = three.DEST
WORK = three.WORK = prev.WORK = first.WORK = base.WORK = RAM.with_name('server4')
DEST = first.DEST = SOURCE.with_name('server4')
KERNEL = WORK/'kernel-build'
CONFIG = 'f1395e2f520cbfaad1600e096e3c56fb5cada36bb8d74e354cafebde4f6868c8'
LIVE = first.MAIN/'workspace/private/outputs/s22plus-abl-dt-d0-20261027-1/live.fdt'
PERF = first.MAIN/'workspace/public/src/platform/base_v2/perf'


def donor():
    require(sha(SOURCE/'boot.img')=='6521c5b56458c869a8630da489c30d8e133331b7948d6cad979bf83138963f43'
            and sha(SOURCE/'delivery.json')=='375801bca9fc2f48c754aee5cb766a11dd104f6d0624830f08b5e69a2c167328',
            'server3 donor')
    data=(SOURCE/'boot.img').read_bytes()
    magic=bytes.fromhex('28b52ffd')
    require(data.count(magic)==1 and data.count(first.TREE.read_bytes())==1, 'server3 B members')
    offset=data.index(magic)
    archive=data[offset:offset+21090773]
    require(hashlib.sha256(archive).hexdigest()=='1a612f8e877aca29bcaba27090bdb574841b3e1e6a9c26769f76f17f3c591691',
            'server3 archive')
    return sk.unpack(gzip.compress(sp.check_output(['zstd','-dc'],input=archive),mtime=0))


def build():
    three.donor=donor
    three.build()
    (WORK/'dtb').rename(WORK/'base.dtb')


def overlay():
    for name,digest in [('build_dt.py','d3e50687cc53d2f4f73d030256a0f5bfa7427672a2d4d9285cd52004d1088cca'),
                        ('g0q-bwmon.dtso','afb45423ce0d371760993de662408a29817623fea6f724767a1c52775cfe0929')]:
        require(sha(PERF/name)==digest,'unexpected prepared overlay')
    sys.path.insert(0,str(PERF))
    import build_dt as dt
    out=WORK/'overlay'
    out.mkdir(exist_ok=True)
    dt.build(WORK/'src',ARM/'dtb',LIVE,out)
    require(sha(first.TREE)==prev.DTB,'wrong B')
    tree=out/'merged.dtb'
    sp.run(['fdtoverlay','-i',first.TREE,'-o',tree,out/'bwmon.dtbo'],check=True)
    validate(tree)
    print('B with two monitors',sha(tree))


def validate(tree):
    sys.path.insert(0,str(PERF))
    import build_dt as dt
    from prepare import RDX_NODE, memreserve
    original = dt.nodes(ARM/'dtb')
    original.pop(RDX_NODE)
    before, after, stock = dt.nodes(first.TREE), dt.nodes(tree), dt.nodes(LIVE)
    require(sha(first.TREE)==prev.DTB and original==before and
            memreserve(ARM/'dtb')==memreserve(first.TREE)==memreserve(tree),'reservation delta')
    dt.validate(before,after,{'cpu':dt.resources(stock,'llcc',4),'llcc':dt.resources(stock,'ddr',5)})
    return after


def image():
    src=KERNEL/'arch/arm64/boot/Image'
    data=src.read_bytes()
    cfg=zlib.decompress(data[data.index(b'IKCFG_ST')+8:],31)
    require(hashlib.sha256(cfg).hexdigest()==CONFIG and cfg==(KERNEL/'.config').read_bytes()
            and cfg==(RAM/'kernel-build/.config').read_bytes().replace(b'CONFIG_QCOM_ICC_BWMON=m',
                                                                        b'CONFIG_QCOM_ICC_BWMON=y'),
            'unexpected kernel config')
    require(b'llcc_req=' in data and b'mccc_period_ps=' in data and b'S4_MEM' in data,'kernel features')
    require((KERNEL/'include/config/kernel.release').read_bytes()==
            (RAM/'kernel-build/include/config/kernel.release').read_bytes(),'module ABI')
    shutil.copyfile(src,WORK/'Image')
    print('Image',len(data),sha(src))


def loader(*, init_sha='1bb148c0c828d3cb034b7d1e5a10ae7eef794018123da77485aa4151765305b3'):
    shutil.copyfile(WORK/'overlay/merged.dtb',WORK/'dtb')
    import struct
    from s22plus_native_records_v3 import publish, pin
    sys.path[:0] = [str(RAM/'support/python-deps'),str(base.SRC/'mainline/s22plus_canary_h0')]
    import build_loader
    import qualify_loader
    from prepare import fixed_reservations, ranges
    dest = WORK/'carrier'
    dest.mkdir()
    kernel = KERNEL
    config = pin(kernel/'.config')
    tree, image, guest = WORK/'dtb', WORK/'Image', WORK/'capped/board-final'
    live = LIVE
    require(config['sha256']==CONFIG
            and sha(image)==sha(kernel/'arch/arm64/boot/Image')
            and sha(guest/'init')==init_sha,
            'armed kernel or init')
    original = validate(tree)
    require(sha(tree)=='5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb','server4 DT')
    banks, = [ranges(n['reg']) for n in original.values() if n.get('device_type')==b'memory\0']
    prep = publish(dest/'prepared.json', dict(kernel_build=str(kernel), live_fdt=pin(live),
                   config_sha256=config['sha256'], dtb_sha256=sha(tree), memory_banks=banks,
                   candidate_reservations=fixed_reservations(original)))
    header = image.read_bytes()[:64]
    offset,size,flags = struct.unpack_from('<QQQ',header,8)
    require(header[56:60]==b'ARM\x64' and offset==0 and size>=image.stat().st_size and flags==10,'Image header')
    publish(dest/'kernel-1-result.json', dict(image=str(image), sha256=sha(image), runtime_size=size,
            text_offset=offset, flags=flags, config_sha256=config['sha256'],
            command=dict(prepared_sha256=prep['sha256'],script=pin(Path(__file__)))))
    publish(dest/'result.json',dict(vm=False, dtb=pin(tree), initrd_address=build_loader.INITRD,
            kernel_release=(kernel/'include/config/kernel.release').read_text().strip(),
            inputs=[config,pin(guest/'init'),pin(RAM/'board/transport',maximum=32<<20)], initramfs=pin(guest/INITRD,maximum=32<<20)))
    build_loader.build(RAM/'support',dest,dest,dest/'loader',rdx_h0=True)
    qualify_loader.qualify(dest/'loader',dest/'loader-tests')


def pack():
    import package
    import delivery
    _, peer = delivery.reader()
    package.pack()
    delivery.create(WORK/'capped/board-final',WORK/'carrier/package',DEST,peer.station.ARMED_STUDY)


if __name__=='__main__':
    os.umask(0o077)
    WORK.mkdir(mode=0o700,exist_ok=True)
    os.environ.update(TMPDIR=str(WORK),GIT_OPTIONAL_LOCKS='0',DEBUGINFOD_URLS='')
    {'build':build,'overlay':overlay,'image':image,'loader':loader,'pack':pack}[sys.argv[1]]()

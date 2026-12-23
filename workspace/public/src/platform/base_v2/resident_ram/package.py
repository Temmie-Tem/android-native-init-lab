"""Reuse the retained loader tests and deterministic BOOT-v4 packager."""
import os
from pathlib import Path
import shutil
import sys

from ram_build import INITRD, RAM, LAB, MAIN, WORK, HERE, DONORS, read, sha, require

PRIVATE = LAB/'workspace/private'
SUPPORT = WORK/'support'
TOOLS = MAIN/'workspace/private/outputs/s22plus-mainline-loader-h0-20261028-1'
BOARD = WORK/'board-final'
CARRIER = WORK/'carrier'


def retain():
    # No kernel source copies. The original boot envelope is a private input.
    for name in ['tools/magisk-v30.7/magiskboot','tools/lz4/root/usr/bin/lz4',
                 'outputs/s22plus_magisk_root_boot_only/boot.img']:
        dst=PRIVATE/name
        dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not dst.exists():
            shutil.copy2(MAIN/'workspace/private'/name,dst)
    qroot=PRIVATE/'tools/qemu-arm64-10.2.1/root'
    qroot.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not (qroot/'usr').exists():
        (qroot/'usr').symlink_to(WORK/'qemu')
    base=MAIN/'workspace/private/outputs/s22plus-mainline-canary-h0-20261027-1'
    for src in (base/'uniloader-upstream',TOOLS/'python-deps',TOOLS/'gdb-deps'):
        if not (SUPPORT/src.name).exists():
            shutil.copytree(src,SUPPORT/src.name,symlinks=True)
    patch=Path('r0q-port/kernel/uniloader-patches/0001-dtb-relocate.patch')
    (SUPPORT/patch).parent.mkdir(parents=True,exist_ok=True)
    if not (SUPPORT/patch).exists():
        shutil.copyfile(base/patch,SUPPORT/patch)


def loader():
    retain()
    sys.path.insert(0,str(SUPPORT/'python-deps'))
    import unicorn
    from acm import package as acm
    require(Path(unicorn.__file__).is_relative_to(SUPPORT),'wrong loader emulator')
    acm.KERNEL=RAM/'kernel-build'
    acm.IMAGE=WORK/'Image'
    acm.HERE=HERE
    require(sha(acm.KERNEL/'arch/arm64/boot/Image')==sha(acm.IMAGE),'kernel drift')
    src=WORK/'board'
    require(sha(src/'build-sk02.json')==DONORS['board'] and
            sha(src/'transport')==read(src/'build-sk02.json')['transport'],'station relay')
    files={k:acm.pkg.big(p) for k,p in dict(kernel=acm.IMAGE,dtb=WORK/'dtb',init=BOARD/'init',
                                            initramfs=BOARD/INITRD,transport=src/'transport').items()}
    CARRIER.mkdir(mode=0o700)
    prep,case=acm.prepare(CARRIER,files)
    acm.pkg.build_loader.build(SUPPORT,prep,case,CARRIER/'loader',kernel_label='session')
    acm.pkg.qualify_loader.qualify(CARRIER/'loader',CARRIER/'loader-tests')


def pack():
    sys.path.insert(0,str(LAB/'workspace/public/src/mainline/s22plus_canary_h0'))
    from package_loader import package
    package(CARRIER/'loader',CARRIER/'loader-tests',CARRIER/'entry-tests',CARRIER/'package')


if __name__=='__main__':
    os.umask(0o077)
    os.environ.update(TMPDIR=str(WORK),GIT_OPTIONAL_LOCKS='0',DEBUGINFOD_URLS='')
    {'retain':retain,'loader':loader,'pack':pack}[sys.argv[1]]()

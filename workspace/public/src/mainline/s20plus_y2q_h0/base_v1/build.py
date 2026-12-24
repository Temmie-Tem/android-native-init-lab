"""Standalone S20+ RAM base. No device operations. python3 -B build.py OUT"""
from pathlib import Path
import ipaddress
import json
import os
import re
import shutil
import subprocess as sp
import sys

import ramdisk as ram
from loader.package import package

here, out, c, inputs = ram.here, ram.d, ram.c, ram.station
src = out/'linux'
config = {
    'board': 'b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f',
    'model': 'c7e7f6d6e4f109eb4fae6efa11f7f0bda91a774e9622f3f57f4f68038afb2abd',
}
vm_options = ('KALLSYMS NET_CORE VIRTIO_MENU PCI_HOST_GENERIC VIRTIO_NET USB_USBNET '
              'VIRTIO_CONSOLE USB USB_ACM USB_DWC3_GADGET USB_DUMMY_HCD VIRTIO_MMIO')


def run(*args, **opts):
    sp.run(args, check=True, **opts)


def kernel(mode, *, flags=(), pins=config):
    obj = out/('obj-'+mode)
    obj.mkdir()
    conf = obj/'.config'
    shutil.copyfile(here/'y2q.fragment',conf)
    if mode == 'model':
        flags = [part for name in vm_options.split() for part in ('-e',name)] + list(flags)
    if flags:
        run(src/'scripts/config','--file',conf,*flags)
    with (out/(mode+'.log')).open('wb') as log:
        for target in ('olddefconfig','Image'):
            run('make','-s','-j6','-C',src,'O='+str(obj),'ARCH=arm64',
                'CROSS_COMPILE=aarch64-linux-gnu-',target,stdout=log,stderr=sp.STDOUT)
            actual = ram.sha(conf)
            if actual != pins[mode]:
                raise ValueError(f'check={mode}_config_sha256 value={actual} limit={pins[mode]}')
    run('file',obj/'arch/arm64/boot/Image',obj/'init/base.o')
    return obj


def apply(patch):
    run('patch','--batch','--fuzz=0','-s','-p1',cwd=src,input=patch.read_bytes())


def board():
    run('aarch64-linux-gnu-gcc','-E','-nostdinc','-undef','-D__DTS__','-x','assembler-with-cpp',
        '-I',src/'scripts/dtc/include-prefixes','-I',src/'arch/arm64/boot/dts/qcom',
        here/'y2q.dts','-o',out/'board.pp')
    dt = c/'board.dtb'
    with (out/'dtc.log').open('wb') as log:
        run('dtc','-I','dts','-O','dtb','-o',dt,out/'board.pp',stderr=log)
    def sorted_tree(path):
        return sp.check_output(['dtc','-q','-s','-I','dtb','-O','dts',path])
    assert ram.sha(dt) == 'f5eb24ea813ce456f90ec6d995df709fcacc65886259bd21d7fd15ba458caa9b'
    assert sorted_tree(dt) == sorted_tree(inputs/'reference.dtb')
    assert ram.sha(inputs/'reference.config') == config['board']


def main():
    assert __debug__ and len(sys.argv) == 2 and not (out/'packaged').exists()
    os.nice(10)
    (out/'tmp').mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(out/'tmp'), PYTHONDONTWRITEBYTECODE='1',
                      KBUILD_BUILD_USER='lab', KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                      KBUILD_BUILD_TIMESTAMP='2026-12-23 00:00:00 UTC')
    manifest = json.loads((inputs/'manifest.json').read_text())
    assert manifest == {str(f.relative_to(inputs)):ram.sha(f) for f in inputs.rglob('*')
                        if f.is_file() and f != inputs/'manifest.json'}
    archive = inputs/'linux-7.2.11.tar.xz'
    assert ram.sha(archive) == 'fd0fc479f983a8c05313f13e9c36330fe6651cf725396748c40d5cd93fa1e6a4'
    assert ram.sha(inputs/'dtbo') == 'b1135536cc5016352fa38a5406d42c67197c8134d5215cba8e5bba65f9d9dded'
    (out/'stock').mkdir()
    shutil.copyfile(inputs/'dtbo',out/'stock/dtbo')
    run(sys.executable,'-B',here/'ramdisk.py',out)
    run('file',c/'ramfs/init',c/'ramfs/memlat')
    src.mkdir()
    run('tar','-xf',archive,'-C',src,'--strip-components=1')
    board()
    series = sorted((here/'patches').glob('*.patch'))
    assert [p.name[:2] for p in series] == ['01','02','03','04','05']
    for patch in series[:-1]:
        apply(patch)
    shutil.copytree(here/'init',src/'init',dirs_exist_ok=True)
    shutil.copyfile(c/'peers.h',src/'init/peers.h')
    kernel('board')
    (c/'kernel-build').symlink_to('../obj-board')
    # Only the VM source gains simulated peripherals. Separate object directories.
    apply(series[-1])
    kernel('model')
    host = re.search(r'WIFI_PC (\d+)U',(c/'peers.h').read_text())
    link = out/'connect.sh'
    link.write_text((here/'client.in').read_text().replace('BOUND_HOST',str(ipaddress.IPv4Address(int(host[1])))))
    link.chmod(0o700)
    run('bash','-n',link)
    package(out)


if __name__ == '__main__':
    main()

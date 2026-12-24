"""Kernel helpers for build.py. No device operations."""
from pathlib import Path
import shutil
import subprocess as sp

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

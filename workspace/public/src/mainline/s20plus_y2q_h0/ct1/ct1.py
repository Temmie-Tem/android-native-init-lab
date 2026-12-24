"""H0 only. Run kernel under the shared build lock. Reuse the reviewed y2q sources."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import sys

here = Path(__file__).resolve().parent
base, server = here.parent/'base_v1', here.parent/'server'
sys.path[:0] = [str(base), str(server)]
import ramdisk as r
import build as b
from o1_config import options

p, c, src, inputs = r.d, r.c, b.src, r.station
assert __debug__ and not (p/'packaged').exists()
os.environ.update(TMPDIR=str(p/'tmp'), KBUILD_BUILD_USER='lab',
                  KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                  KBUILD_BUILD_TIMESTAMP='2026-12-24 00:00:00 UTC')
o1, timer_pins=options('s20-o1b', b.config)
symbols=('USER_NS CFS_BANDWIDTH NET_CORE VETH NF_CONNTRACK NF_NAT NF_TABLES NFT_CT '
         'NFT_MASQ NFT_NAT NF_TABLES_IPV4 '
         'NF_NAT_MASQUERADE NETFILTER_NETLINK').split()
flags=o1+tuple(w for sym in symbols for w in ('-e',sym))
pins={'board':'c22b9c5e813c27ca963db3f7a4da348e14ac4753ac3ff89bb2dff3c68432194b',
      'model':'4c67f88805acc71298b7a06741ea9fc87fbb67dfe39ebe33b1051e3be673630f'}


def prepare():
    assert json.loads((inputs/'manifest.json').read_text()) == {
        str(f.relative_to(inputs)):r.sha(f) for f in inputs.rglob('*')
        if f.is_file() and f != inputs/'manifest.json'}
    archive = inputs/'linux-7.2.11.tar.xz'
    assert r.sha(archive) == 'fd0fc479f983a8c05313f13e9c36330fe6651cf725396748c40d5cd93fa1e6a4'
    (p/'stock').mkdir(exist_ok=True)
    shutil.copyfile(inputs/'dtbo',p/'stock/dtbo')
    r.old=r.unpack((inputs/'station.cpio').read_bytes())
    r.identity()
    src.mkdir()
    b.run('tar','-xf',archive,'-C',src,'--strip-components=1')
    b.board()
    for patch in sorted((base/'patches').glob('*.patch'))[:-1]:
        b.apply(patch)
    shutil.copytree(base/'init',src/'init',dirs_exist_ok=True)
    shutil.copyfile(c/'peers.h',src/'init/peers.h')
    for name in ('01-guardian','02-home-ssh','03-panel-shadow'):
        b.apply(server/(name+'.patch'))


def config(mode):
    obj=p/('check-'+mode)
    obj.mkdir(exist_ok=True)
    conf=obj/'.config'
    opt=[part for name in b.vm_options.split() for part in ('-e',name)] if mode=='model' else []
    for additions in (o1,flags):
        shutil.copyfile(base/'y2q.fragment',conf)
        b.run(src/'scripts/config','--file',conf,*opt,*additions)
        b.run('make','-s','-j6','-C',src,'O='+str(obj),'ARCH=arm64',
              'CROSS_COMPILE=aarch64-linux-gnu-','olddefconfig')
        if additions==o1:
            assert r.sha(conf)==timer_pins[mode]
            shutil.copyfile(conf,p/('o1b-'+mode+'.config'))
    print(mode,r.sha(conf))
    print('missing',[s for s in symbols if f'CONFIG_{s}=y\n' not in conf.read_text()])


if __name__=='__main__':
    action=sys.argv[2]
    if action=='prepare':
        prepare()
        for mode in ['board','model']:
            config(mode)
    elif action=='kernel':
        b.kernel('board',flags=flags,pins=pins)
        b.apply(base/'patches/05-fixture.patch')
        b.apply(server/'04-guest.patch')
        b.kernel('model',flags=flags,pins=pins)
        (c/'kernel-build').symlink_to('../obj-board')
    elif action=='package':
        for target in pins:
            assert r.sha(p/('obj-'+target)/'.config')==pins[target]
        b.package(p)

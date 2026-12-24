"""Run OUT kernel under the shared kbuild lock, then OUT root and OUT package.
For the second duration use OUT share FIRST before root and package.
Start with a fresh private analysis/OUT directory.
Run OUT root [1800|21600] for a fresh S20+ root from the verified overlay."""
from pathlib import Path
import ipaddress
import json
import os
import re
import shutil
import sys
from o1_config import options

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent/'base_v1'), str(here.parents[2])]
from scripts.lab.build_inputs import materialize, resolve
import build as b
import ramdisk as r

p, c, inputs = r.d, r.c, r.station
flags, pins = options(p.name, b.config)
mode = sys.argv[2]
if flags and (mode == 'share' or (mode == 'root' and sys.argv[3:] != ['1800'])):
    raise ValueError(f'check=o1_variant value={sys.argv[2:3]+sys.argv[3:]} limit=own-kernel,1800')
assert __debug__ and not (p/'packaged').exists()
(p/'tmp').mkdir(exist_ok=True)
os.environ.update(TMPDIR=str(p/'tmp'), KBUILD_BUILD_USER='lab',
                  KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                  KBUILD_BUILD_TIMESTAMP='2026-12-24 00:00:00 UTC')
if mode in ('kernel', 'share', 'root', 'package'):
    materialize(resolve('s20-base'), inputs)
if mode in ('kernel', 'share'):
    manifest = json.loads((inputs/'manifest.json').read_text())
    assert manifest == {str(f.relative_to(inputs)):r.sha(f) for f in inputs.rglob('*')
                        if f.is_file() and f != inputs/'manifest.json'}
    archive = inputs/'linux-7.2.11.tar.xz'
    assert r.sha(archive) == 'fd0fc479f983a8c05313f13e9c36330fe6651cf725396748c40d5cd93fa1e6a4'
    assert r.sha(inputs/'dtbo') == 'b1135536cc5016352fa38a5406d42c67197c8134d5215cba8e5bba65f9d9dded'
    (p/'stock').mkdir(exist_ok=True)
    shutil.copyfile(inputs/'dtbo',p/'stock/dtbo')
    r.old = r.unpack((inputs/'station.cpio').read_bytes())
    r.identity()
    if mode == 'share':
        other = Path(sys.argv[3]).resolve(strict=True)
        assert other.parent == p.parent and other != p
        # The two kernels share the USB subnet and PC. Keys and MACs differ.
        link = (other/'link.env').read_text().splitlines()[:2]+(p/'link.env').read_text().splitlines()[2:]
        (p/'link.env').write_text(''.join(v+'\n' for v in link))
        r.identity()
        assert (c/'peers.h').read_bytes() == (other/'candidate/peers.h').read_bytes()
        assert (p/'keys/client.pub').read_bytes() != (other/'keys/client.pub').read_bytes()
        for target in ('board','model'):
            for item in ('.config','System.map','arch/arm64/boot/Image'):
                rel = Path('obj-'+target)/item
                (p/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(other/rel,p/rel)
        shutil.copyfile(inputs/'reference.dtb',c/'board.dtb')
    else:
        src = b.src
        src.mkdir()
        b.run('tar','-xf',archive,'-C',src,'--strip-components=1')
        b.board()
        series = sorted((r.here/'patches').glob('*.patch'))
        assert [f.name[:2] for f in series] == ['01','02','03','04','05']
        for patch in series[:-1]:
            b.apply(patch)
        shutil.copytree(r.here/'init',src/'init',dirs_exist_ok=True)
        shutil.copyfile(c/'peers.h',src/'init/peers.h')
        for name in ('01-guardian','02-home-ssh','03-panel-shadow'):
            b.apply(here/(name+'.patch'))
        b.kernel('board', flags=flags, pins=pins)
        b.apply(series[-1])
        b.apply(here/'04-guest.patch')
        b.kernel('model', flags=flags, pins=pins)
    (c/'kernel-build').symlink_to('../obj-board')
elif mode == 'root':
    from overlay import overlay
    assert len(sys.argv) in (3, 4)
    seconds = sys.argv[3] if len(sys.argv) == 4 else '21600'
    assert seconds in ('1800','21600')
    b.run('fdtput','-tu',c/'board.dtb','/','samsung,server-seconds',seconds)
    if not (p/'base.zst').exists():
        b.run(sys.executable,'-B',r.here/'ramdisk.py',p)
        (c/'initrd.gz').rename(p/'base.zst')
    b.run('file',c/'ramfs/init',c/'ramfs/memlat')
    overlay(resolve('s20-overlay')/'init.cpio.zst', int(seconds))
    host = re.search(r'WIFI_PC (\d+)U',(c/'peers.h').read_text())
    link = p/'connect.sh'
    link.write_text((r.here/'client.in').read_text().replace('BOUND_HOST',str(ipaddress.IPv4Address(int(host[1])))))
    link.chmod(0o700)
    b.run('bash','-n',link)
elif mode == 'package':
    for target in ('board','model'):
        actual = r.sha(p/('obj-'+target)/'.config')
        if actual != pins[target]:
            raise ValueError(f'check={target}_config_sha256 value={actual} limit={pins[target]}')
    b.package(p)
else:
    raise ValueError(mode)

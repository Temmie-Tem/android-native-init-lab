"""Reproduce the archived server4 donor before applying the current policy."""
import hashlib
import os
from pathlib import Path
import shutil
import sys

from server4 import ARM, WORK, base, prev, require, sha, sk
from server4_diag import instrument

HEADER = Path(__file__).with_name('server_heat.h')
HEAT_KERNEL = 'c422d7803d9cc35f94a8f998758a183890f3dff135846b6a28104bc741de1499'

def constant(key):
    return int(HEADER.read_text().split('#define '+key+' ')[1].splitlines()[0].rstrip('U'))


def threshold(current):
    key = 'S4_CPU_STOP_MC' if current else 'S4_LEGACY_MC'
    return constant(key)


STOP = threshold(True)
PRIME = constant('S4_PRIME_KHZ')
CAP = WORK/'capped'


def upgrade(dest):
    # Do this after the historical digest checks, before the final compile.
    p = dest/'meter.h'
    p.write_text(base.only(p.read_text(),'S4_ACTIVE_STOP S4_LEGACY_MC','S4_ACTIVE_STOP S4_CPU_STOP_MC'))
    p = dest/'board_live.inc'
    src = base.only(p.read_text(),'static int thermal(', 'static int s4_scan(')
    src = base.only(src,'static int lease_info(', '#include "server_heat.inc"\nstatic int lease_info(')
    p.write_text(base.only(src,'peak<70000,"backstop_mc",peak,70000',
                               'peak<S4_CPU_STOP_MC,"backstop_mc",peak,S4_CPU_STOP_MC'))
    p = dest/'ram_guard.h'
    p.write_text(base.only(p.read_text(),'w->peak_mc < 70000','w->peak_mc < S4_CPU_STOP_MC'))
    shutil.copyfile(HEADER.with_suffix('.inc'),dest/'server_heat.inc')


CASES = {
    'vm-long': ('vm-final',1800,'0c1ba314ee009534a88f216d62ccf86a3246ea3f260fb2b479d2d06fef8be70e'),
    'board-final': ('board-final',1800,'3c32746add4e48f83737a5efd2c36beff118ff5d13c997894a26c9e14ca881d7'),
    'vm-short': ('vm-blocked',300,'56f31e53168bcc0c9c2eaebe3bb680865162f070770503f62873a0756e2bc74e'),
}


def compile_case(name, *, target=None, current=False):
    source, seconds, digest = CASES[name]
    src = ARM/source
    dest = target or CAP/name
    dest.mkdir(parents=True)
    for file in src.iterdir():
        if file.suffix in ('.inc','.h','.c'):
            shutil.copyfile(file,dest/file.name)
    flags = ['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'] if name.startswith('vm-') else []
    flags.append(f"-fmacro-prefix-map={dest}={src}")
    base.compile_init(dest,seconds,flags)
    require((target is not None or sha(WORK/name/'init')==digest) and sha(src/'init')==sha(dest/'init')==digest,'donor init mismatch')
    shutil.copyfile(HEADER,dest/HEADER.name)
    with (dest/'meter.h').open('a') as f:
        f.write('\n#include "server_heat.h"\n#define S4_ACTIVE_STOP S4_LEGACY_MC\n')
    for member, original, count in [('meter.c','s->cpu_mc >= 70000',2),
                                     ('board_live.inc','zones[j]>=70000',1)]:
        p = dest/member
        data = p.read_text()
        require(data.count(original)==count,'unexpected CPU check')
        p.write_text(data.replace(original,original.replace('70000','S4_ACTIVE_STOP')))
    base.compile_init(dest,seconds,flags)
    require(sha(dest/'init')=={
        'vm-long': '71af24368adc2fb8997c33a947c3189d30fb6816ac3dbd53bd2a442736fa9d73',
        'vm-short': '78a5bd7c0128f6d8bd66441811b71f6c366cfeef5629c16320d254b8f3f4b043',
        'board-final': '60c7d99927d59e7fe0750220a7cdcdca7d8d6a6c4081b1dc0155e6271e243955',
    }[name], 'pre-diagnostic server4 init changed')
    instrument(dest)
    if current: upgrade(dest)
    base.compile_init(dest,seconds,flags)
    print(name,sha(dest/'init'),flush=True)


def emit(name):
    dest = CAP/name
    src = WORK/name
    rows = sk.unpack((src/'init.cpio.gz').read_bytes())
    require(rows['init'][0]==(src/'init').read_bytes(),'uncapped donor')
    rows['init']=((dest/'init').read_bytes(),*rows['init'][1:])
    wifi='network/modules/brcmfmac.ko'
    driver=WORK/'module/brcmfmac/brcmfmac.ko'
    require(hashlib.sha256(rows[wifi][0]).hexdigest()==
            'a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a',
            'unexpected resident Wi-Fi driver')
    require(sha(driver)=='e9cd8e8400850046ae4caf4729a22cab69c3c68f592a4322c02e469bf1d3bd95',
            'unexpected server4 P driver')
    rows[wifi]=(driver.read_bytes(),*rows[wifi][1:])
    stamp=rows['identity/binding'][0]
    if name.startswith('vm-'):
        shutil.copytree(src/'keys',dest/'keys')
        stamp=os.urandom(32)
        (dest/'keys/binding').write_bytes(stamp)
    prev.emit(dest,rows,stamp)


if __name__=='__main__':
    os.umask(0o077)
    os.environ['TMPDIR']=str(WORK)
    for name in CASES:
        compile_case(name,current=True)
    for name in CASES:
        emit(name)

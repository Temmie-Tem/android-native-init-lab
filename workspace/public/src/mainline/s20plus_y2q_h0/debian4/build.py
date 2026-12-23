"""Debian4 from the retained Debian3 source overlay. Host only, one stage at a time."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
step = sys.argv[1]
p, old, donor, station, armed, private = [Path(x).resolve(strict=True) for x in sys.argv[2:]]
assert __debug__ and p.parent == here.parents[4]/'private/analysis' and p != old
os.umask(0o077)
(p/'tmp').mkdir(exist_ok=True)
os.environ.update(TMPDIR=str(p/'tmp'), PYTHONDONTWRITEBYTECODE='1', KBUILD_BUILD_USER='lab',
                  KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                  KBUILD_BUILD_TIMESTAMP='2026-12-23 00:00:00 UTC')
c = p/'candidate'
sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(old/'packaged/AP.tar.md5') == 'a1dab4eff91016052c7e0fc0d7f8f726ae04b1ebdaf4fcb861402341859c65be'
# Debian2's verified overlay plus debian3.patch and headers, without the two identity headers.
OVERLAY = dict(board='e42aea9e3cbd4008b0cb4835cd16ebee6c92326ed32123e51e03d19a3d34c09e',
               model='45ca17643335bc72d0b1fa213753c0494b1d369dace750ba6ad1bb7d4f975c21')
CONFIG = dict(board='b8614add70afd9e030686aeeb914e9fb38c4e5c56654c32b6d4cfd95e7a92e4f',
              model='c7e7f6d6e4f109eb4fae6efa11f7f0bda91a774e9622f3f57f4f68038afb2abd')
PRIVATE = ('peers.h','y2q-trial-data.h')
sys.path.insert(0,str(base))
sys.argv = [str(base/'ramdisk.py'),str(p),str(station),str(armed),str(private)]


def run(*args, **opts):
    sp.run(args, check=True, **opts)


def root():
    tool = here.parent/'memfix/memlat.c'
    assert sha(tool) == '21086bf53eaff70bb3240ba2f163061fe3393ab99e5eb0cad83138cb2b563a69'
    (c/'ramfs').mkdir(parents=True,exist_ok=True)
    run('aarch64-linux-gnu-gcc','-O3','-static','-s','-Wall','-Wextra','-Werror',
        tool,'-o',c/'ramfs/memlat')
    # Let UID 1000 read the bounded kernel ring. Clearing it and /dev/kmsg stay root only.
    entry = (base/'resident.inc').read_text()
    mark = '    /* Admission latches'
    assert entry.count(mark) == 1
    entry = entry.replace(mark,'    (void)write_attribute("/proc/sys/kernel/dmesg_restrict", "0");\n'+mark)
    source = (base/'ramdisk.py').read_text()
    for a,b in (("""'\\n#include "resident.inc"\\n'""","'\\n'+entry"),
                ('    raw = archive(rows)',r"""
    for name in ('panel','klog'):
        file('usr/bin/'+name,(delta/name).read_bytes(),0o755)
    file('usr/bin/memlat',(c/'ramfs/memlat').read_bytes(),0o755)
    file('usr/bin/heartbeat',(here.parent/'long/heartbeat').read_bytes(),0o755)
    file('usr/bin/status',rows['usr/bin/status'][0]+b'cat /sys/kernel/y2q_panel\n',0o755)
    raw = archive(rows)""")):
        assert source.count(a) == 1,a
        source = source.replace(a,b)
    exec(compile(source,sys.argv[0],'exec'),dict(__file__=sys.argv[0],__name__='__main__',delta=here,entry=entry))
    for file in ['keys/client','keys/host.openssh','link.env','candidate/build-id.h']:
        assert (p/file).read_bytes() != (old/file).read_bytes()
    (p/'stock').mkdir(exist_ok=True)
    shutil.copyfile(old/'stock/dtbo',p/'stock/dtbo')


def kernel(mode):
    src, obj = p/('linux-'+mode), p/('obj-'+mode)
    overlay = old/'retained'/mode
    rows = {str(f.relative_to(overlay)):sha(f) for f in overlay.rglob('*')
            if f.is_file() and f.name not in PRIVATE}
    assert hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest() == OVERLAY[mode]
    if not src.exists():
        obj.mkdir(exist_ok=True)
        run('cp','-a',donor/('model-src' if mode=='model' else 'candidate/linux-7.2.11'),src)
        shutil.copyfile(old/obj.name/'.config',obj/'.config')
    # Start every build from Debian3's overlay so that the patch applies exactly once.
    dest = p/'retained'/mode
    shutil.rmtree(dest,ignore_errors=True)
    shutil.copytree(overlay,dest)
    for f in PRIVATE:
        shutil.copyfile(c/f,dest/'init'/f)
    (dest/'init/adc.h').unlink()
    (src/'init/adc.h').unlink(missing_ok=True)
    for f in here.glob('*.h'):
        shutil.copyfile(f,dest/'init'/f.name)
    run('patch','--batch','--fuzz=0','-p1','--no-backup-if-mismatch',cwd=dest,
        input=(here/'debian4.patch').read_bytes())
    # No loader option any more. Unused clocks go off, except the inherited display branches.
    gcc = (dest/'drivers/clk/qcom/gcc-sm8250.c').read_text()
    kept = re.findall(r'\.name = "(\w+)",\n\s*\.flags = CLK_IGNORE_UNUSED,',gcc)
    assert kept == ['gcc_disp_hf_axi_clk','gcc_disp_sf_axi_clk','gcc_disp_xo_clk']
    assert gcc.count('VOTABLE | KEEP_IF_ON') == 4 and gcc.count('KEEP_IF_ON') == 4
    for f in dest.rglob('*'):
        t = src/f.relative_to(dest)
        if f.is_file() and (not t.exists() or t.read_bytes() != f.read_bytes()):
            shutil.copyfile(f,t)
    run('make','-s','-j8','-C',src,'O='+str(obj),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','Image')
    assert sha(obj/'.config') == CONFIG[mode]
    run('file',*(obj/f for f in ('arch/arm64/boot/Image','init/base.o','drivers/clk/qcom/gcc-sm8250.o')))


def package():
    recipe = (base/'package.py').read_text().replace("'debian1-h0'", "'debian4-h0'")
    assert recipe.count("'debian4-h0'") == 1
    exec(compile(recipe,str(base/'package.py'),'exec'),{})
    run(sys.executable,'-B',base/'pc.py',p)
    new,prev = [json.loads((x/'packaged/pair.json').read_text()) for x in (p,old)]
    assert new['nonce'] != prev['nonce']
    for part in ['ap','only_member','decoded_boot']:
        for key in ['size','sha256']:
            assert new['archives']['rollback'][part][key] == prev['archives']['rollback'][part][key]


if step == 'root':
    root()
elif step in ('board','model'):
    kernel(step)
elif step == 'package':
    package()
else:
    raise SystemExit('root | model | board | package')

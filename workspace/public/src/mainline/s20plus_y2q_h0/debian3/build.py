"""Debian3 from the retained Debian2 source overlay. Host only, run one stage at a time."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
prior = here.parent/'debian2'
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
assert sha(old/'packaged/AP.tar.md5') == 'f6784b6f13348a21c4f671526909ecc4e555156a83a5865f204a261ab4960091'
inputs = json.loads((old/'panel-checks.json').read_text())
sys.path.insert(0,str(base))
sys.argv = [str(base/'ramdisk.py'),str(p),str(station),str(armed),str(private)]


def run(*args, **opts):
    sp.run(args, check=True, **opts)


def root():
    # Debian1 supplies the same private profile and fresh identity as Debian2.
    tool = here.parent/'memfix/memlat.c'
    assert sha(tool) == '21086bf53eaff70bb3240ba2f163061fe3393ab99e5eb0cad83138cb2b563a69'
    (c/'ramfs').mkdir(parents=True,exist_ok=True)
    run('aarch64-linux-gnu-gcc','-O3','-static','-s','-Wall','-Wextra','-Werror',
        tool,'-o',c/'ramfs/memlat')
    run('file',c/'ramfs/memlat')
    ctrl = (prior/'panel').read_text().replace('confirm-dark|idle','confirm-dark|admit|idle')
    assert ctrl.count('admit') == 2
    source = (base/'ramdisk.py').read_text()
    assert source.count('    raw = archive(rows)') == 1
    source = source.replace('    raw = archive(rows)',r"""
    file('usr/bin/panel',ctrl,0o755)
    file('usr/bin/memlat',(c/'ramfs/memlat').read_bytes(),0o755)
    file('usr/bin/heartbeat',(here.parent/'long/heartbeat').read_bytes(),0o755)
    file('usr/bin/status',rows['usr/bin/status'][0]+b'cat /sys/kernel/y2q_panel\n',0o755)
    raw = archive(rows)""")
    exec(compile(source,sys.argv[0],'exec'),dict(__file__=sys.argv[0],__name__='__main__',ctrl=ctrl))
    for file in ['keys/client','keys/host.openssh','link.env','candidate/build-id.h']:
        assert (p/file).read_bytes() != (old/file).read_bytes()
    (p/'stock').mkdir(exist_ok=True)
    shutil.copyfile(old/'stock/dtbo',p/'stock/dtbo')


def kernel(mode):
    src, obj = p/('linux-'+mode), p/('obj-'+mode)
    overlay = old/'retained'/mode
    if not src.exists():
        obj.mkdir()
        run('cp','-a',donor/('model-src' if mode=='model' else 'candidate/linux-7.2.11'),src)
        shutil.copyfile(old/obj.name/'.config',obj/'.config')
    for f in overlay.rglob('*'):
        if f.is_file():
            assert sha(f)==inputs['retained'][str(f.relative_to(old))]
    run('cp','-a',str(overlay)+'/.',str(src)+'/')
    for f in ['peers.h','y2q-trial-data.h']:
        shutil.copyfile(c/f,src/'init'/f)
    for f in here.glob('*.h'):
        shutil.copyfile(f,src/'init'/f.name)
    run('patch','--batch','--fuzz=0','-p1','--no-backup-if-mismatch',cwd=src,
        input=(here/'debian3.patch').read_bytes())
    run('make','-s','-j6','-C',src,'O='+str(obj),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','Image')
    assert sha(obj/'.config') == inputs['files'][obj.name+'/.config']
    run('file',*(obj/f for f in ('arch/arm64/boot/Image','init/base.o','kernel/reboot.o',
                                 'drivers/clk/qcom/gcc-sm8250.o','drivers/clk/qcom/gdsc.o')))
    dest = p/'retained'/mode
    for f in list(overlay.rglob('*')) + [overlay/'init'/h.name for h in here.glob('*.h')]:
        rel = f.relative_to(overlay)
        if (src/rel).is_file():
            (dest/rel.parent).mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src/rel,dest/rel)


def package():
    # Use the loader-only bootargs edit from memladder/variants.py.
    recipe = (base/'package.py').read_text().replace("'debian1-h0'", "'debian3-h0'")
    assert recipe.count('recipe.package(d)') == 1
    def set_args(path):
        text = path.read_text()
        marker = '"rdinit=/init cpuidle.off=1"'
        assert text.count(marker)==1
        path.write_text(text.replace(marker,marker[:-1]+' clk_ignore_unused"'))
    recipe = recipe.replace('recipe.package(d)',"""original = recipe.local_adapter
def adapt(path,pin,changes,bindings):
    assert path == recipe.CONTROL
    copy = "shutil.copyfile(prior/'compose.c',comp)"
    return original(path,pin,changes+[(copy,copy+';set_args(comp)')],dict(bindings,set_args=set_args))
recipe.local_adapter = adapt
recipe.package(d)""")
    exec(compile(recipe,str(base/'package.py'),'exec'),dict(set_args=set_args))
    run(sys.executable,'-B',base/'pc.py',p)
    new,prev = [json.loads((x/'packaged/pair.json').read_text()) for x in (p,old)]
    assert new['nonce']!=prev['nonce']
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

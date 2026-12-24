"""H0 v13p derivative. Run from this directory with absolute private paths.

Create a fresh OUT below workspace/private/analysis and link OUT/input to the
station input directory used by the pinned v1.3 short donor. Use umask 077
and OUT/tmp for TMPDIR. Run in order with Python assertions enabled.

    python3 -B build.py OUT prepare SHORT
    python3 -B build.py OUT kernels SHORT
    python3 -B build.py OUT pack SHORT OPERATOR_PUBLIC
    python3 -B tests/host.py OUT SHORT OPERATOR_PUBLIC PRIVATE_LOG_ROOT >OUT/host.log
    bash check.sh OUT
    bash check.sh OUT receipt

'fast' in place of 'pack' builds a development root only. Never release it.
"""
from pathlib import Path
import fcntl, os, shutil, subprocess as sp, sys

here=Path(__file__).resolve().parent
base=here.parent/'base_v13'
sys.path.insert(0,str(base))
import build as B
from config import LOCKS,pins,flags
from loader import handoff
from build import b,r,p,c,src

def adapt():
    b.apply(here/'power.patch')
    shutil.copyfile(here/'probe.h',src/'init/probe.h')

def compile_one(mode):
    out=p/('obj-'+mode)
    if not out.exists():
        b.kernel(mode,flags=flags,pins=pins)
    else:
        assert r.sha(out/'.config')==pins[mode]
        with (p/(mode+'.log')).open('ab') as log:
            b.run('make','-s','-j6','-C',src,'O='+str(out),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','Image',stdout=log,stderr=sp.STDOUT)
        assert r.sha(out/'.config')==pins[mode]
    print(mode,'Image',r.sha(out/B.IMAGE))

def kernels():
    with (LOCKS/'jobs/kbuild.lock').open('a') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX)
        if not (p/'fixture').exists():
            # The fixture has no Kona RSC or y2q CPU domains.
            parent=here/'parent.patch'
            b.apply(parent)
            compile_one('board')
            b.run('patch','--batch','--fuzz=0','-s','-p1','-R',cwd=src,input=parent.read_bytes())
            b.apply(base/'patches/05-fixture.patch')
            b.apply(base/'patches/06-guest.patch')
            b.apply(here/'tests/model.patch')
            (p/'fixture').touch()
            (c/'kernel-build').symlink_to('../obj-board')
        compile_one('model')

def package(donor,public,fast):
    from board import specialize, IMAGES
    # Materialize the pinned half-hour archive with a fresh identity.
    # Keep the root and safety controls identical. No container startup.
    B.make(donor,public,'half-hour',True)
    rows=dict(r.read(sp.check_output(['zstd','-dc',p/'test.zst'])))
    def put(path,data,mode):
        rows[path]=(data,0o100000|mode,0,0,0)
    b.run('aarch64-linux-gnu-gcc','-Wall','-Wextra','-Werror','-Os','-s',
          here/'study.c','-o',p/'study','-lm')
    b.run('file',p/'study')
    put('usr/bin/v13p',(p/'study').read_bytes(),0o700)
    put('usr/bin/power-read',(here/'power-read').read_bytes(),0o755)
    put('usr/bin/ct1-read',(here/'power-read').read_bytes(),0o755)
    put('etc/systemd/system/ct1.service',(here/'idle.service').read_bytes(),0o644)
    client=(base/'client.py').read_text().split("if args==['watch']")[0]
    client=client.replace('heartbeat && ct1-read','heartbeat && power-read')
    tail=(base/'client.py').read_text().split("if args==['watch']",1)[1].split('if args:\n')[0]
    client+="""if args==['power']:
    raise SystemExit(sp.call(ssh+['power-read'],stdin=sp.DEVNULL,timeout=8))
if args==['watch']"""+tail+"raise SystemExit('usage: ./s20 power | watch | usb status | usb panel ACTION')\n"
    compile(client,'s20','exec')
    (p/'s20').write_text(client)
    (p/'s20').chmod(0o700)
    (p/'ct1-client').unlink()
    packed=r.archive(rows)
    assert dict(r.read(packed))==rows
    z=sp.check_output(['zstd','-q','-T1','-3' if fast else '-19','--check','-c'],input=packed)
    assert sp.check_output(['zstd','-dc'],input=z)==packed
    (c/'initrd.gz').write_bytes(z)
    if fast:
        return
    for mode in pins:
        assert r.sha(p/('obj-'+mode)/'.config')==pins[mode]
        assert r.sha(p/('obj-'+mode)/B.IMAGE)==IMAGES[mode]
    handoff.HERE=specialize(base,p,c/'board.dtb')
    b.package(p)

def main():
    os.nice(10)
    donor=Path(sys.argv[3]).resolve()
    action=sys.argv[2]
    if (p/'packaged').exists():
        raise SystemExit('check=output value=already_packaged limit=fresh_stage')
    (p/'tmp').mkdir(exist_ok=True)
    if action=='prepare':
        B.prepare(donor)
        adapt()
    elif action=='kernels':
        kernels()
    elif action in ('pack','fast'):
        package(donor,Path(sys.argv[4]),action=='fast')
    else:
        raise SystemExit('prepare|kernels|fast|pack')

if __name__=='__main__':
    main()

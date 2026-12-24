"""H0 Linux 7.3.11 profile. Use fresh private analysis directories S and H30.

Use absolute paths. Create both directories and their tmp subdirectories,
umask 077, with TMPDIR in the active private tree. S13 and H13 are the
corresponding retained v1.3 directories. XZ is the retained release archive.
The builder reuses v1.3 and the three displaced files from kernel73_h0.

    python3 -B v14.py S prepare S13 XZ
    python3 -B v14.py S build S13
    python3 -B v14.py S short S13 OPERATOR_PUBLIC
    python3 -B v14.py H30 half-hour S13 OPERATOR_PUBLIC S
    python3 -B host.py S H30 RAW_LOG_ROOT OPERATOR_PUBLIC S13 H13

For each OUT use the original VM-only openssl under OUT/tmp and set H and
F to the retained v1.3 mirror roots. Run bash check.sh OUT, then
python3 -B ../base_v13/tests/receipt.py OUT before removing objects.
"""
from pathlib import Path
import fcntl
import json
import os
import re
import shutil
import subprocess as sp
import sys

here=Path(__file__).resolve().parent
base=here.parent/'base_v13'
port=here.parents[1]/'kernel73_h0/s20'
sys.path.insert(0,str(base))
import build as b
from build import r,p,c,inputs,src
from config import pins as previous
from pins import configs,images
from launch import templates

archive_sha='8113b22d40f3b971283e134e5c666b3ad7f3874d9c1e9bbc0356ca3ff6cfc65e'
def run(*args,**kw):
    sp.run(args,check=True,**kw)

def prepare(donor,archive):
    assert r.sha(archive)==archive_sha
    assert json.loads((inputs/'manifest.json').read_text())=={
        str(f.relative_to(inputs)):r.sha(f) for f in inputs.rglob('*') if f.is_file() and f!=inputs/'manifest.json'}
    b.identity(donor)
    (p/'stock').mkdir()
    shutil.copyfile(inputs/'dtbo',p/'stock/dtbo')
    src.mkdir()
    run('tar','-xf',archive,'-C',src,'--strip-components=1')
    run('aarch64-linux-gnu-gcc','-E','-nostdinc','-undef','-D__DTS__','-x','assembler-with-cpp',
        '-I',base,'-I',src/'scripts/dtc/include-prefixes','-I',src/'arch/arm64/boot/dts/qcom',
        port/'compare.dts','-o',p/'board.pp')
    dt=c/'board.dtb'
    with (p/'dtc.log').open('wb') as log:
        run('dtc','-I','dts','-O','dtb','-o',dt,p/'board.pp',stderr=log)
    print('DT',r.sha(dt))
    assert r.sha(dt)=='f5eb24ea813ce456f90ec6d995df709fcacc65886259bd21d7fd15ba458caa9b'
    def sorted_dt(path):
        return sp.check_output(['dtc','-q','-s','-I','dtb','-O','dts',path])
    assert sorted_dt(dt)==sorted_dt(inputs/'reference.dtb')
    changed=[]
    for file in sorted((base/'patches').glob('0[1-4]-*.patch')):
        for part in re.split(rb'(?=^--- (?:a/|/dev/null))',file.read_bytes(),flags=re.M)[1:]:
            name=Path(part.splitlines()[1][6:].decode())
            override=port/(name.name+'.patch')
            if override.is_file():
                part=override.read_bytes()
                changed.append(name.name)
            run('patch','--batch','--forward','--fuzz=0','-s','-p1',cwd=src,input=part)
    assert sorted(changed)==['i2c-qcom-geni.c','osm-l3.c','pcie-qcom.c']
    shutil.copytree(base/'init',src/'init',dirs_exist_ok=True)
    shutil.copyfile(c/'peers.h',src/'init/peers.h')

def make(mode,target):
    out=p/('obj-'+mode)
    with (p/(mode+'.log')).open('ab') as log:
        run('make','-s','-j4','-C',src,'O='+str(out),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-',
            target,stdout=log,stderr=sp.STDOUT)
    print(mode,target,r.sha(out/'.config'))
    if target=='Image':
        run('file',out/b.IMAGE,out/'init/base.o')
        print(mode,'kernel',r.sha(out/b.IMAGE))

def configure(donor):
    for mode in ('board','model'):
        old=donor/('obj-'+mode)/'.config'
        assert r.sha(old)==previous[mode]
        out=p/('obj-'+mode)
        out.mkdir()
        shutil.copyfile(old,out/'.config')
        make(mode,'olddefconfig')
        (p/(mode+'.diffconfig')).write_bytes(sp.check_output([src/'scripts/diffconfig',old,out/'.config']))

def compile_images():
    for mode in ('board','model'):
        if mode=='model' and not (p/'fixture').exists():
            b.b.apply(base/'patches/05-fixture.patch')
            b.b.apply(base/'patches/06-guest.patch')
            (p/'fixture').touch()
        if mode=='board' and (p/'fixture').exists():
            continue
        assert r.sha(p/('obj-'+mode)/'.config')==configs[mode]
        make(mode,'Image')
        assert r.sha(p/('obj-'+mode)/'.config')==configs[mode]
    if not (c/'kernel-build').exists():
        (c/'kernel-build').symlink_to('../obj-board')

def main():
    os.nice(10)
    action=sys.argv[2]
    donor=Path(sys.argv[3]).resolve(strict=True)
    assert not (p/'packaged').exists()
    (p/'tmp').mkdir(exist_ok=True)
    if not inputs.exists():
        inputs.symlink_to((donor/'input').resolve(strict=True))
    if action in ('prepare','build'):
        with (b.LOCKS/'jobs/kbuild.lock').open('a') as fd:
            fcntl.flock(fd,fcntl.LOCK_EX)
            if action=='prepare':
                prepare(donor,Path(sys.argv[4]).resolve(strict=True))
                configure(donor)
            else:
                compile_images()
        return
    assert action in ('short','half-hour')
    if action=='half-hour':
        b.reuse(donor,Path(sys.argv[5]).resolve(strict=True))
    if not (c/'kernel-build').exists():
        (c/'kernel-build').symlink_to('../obj-board')
    for mode in ('board','model'):
        assert r.sha(p/('obj-'+mode)/'.config')==configs[mode]
        assert r.sha(p/('obj-'+mode)/b.IMAGE)==images[mode]
    b.pins,b.HASH=configs,images
    with templates(b):
        b.make(donor,Path(sys.argv[4]).resolve(strict=True),action,False)

if __name__=='__main__':
    main()

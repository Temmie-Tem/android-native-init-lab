"""Derive U7cw independently from its own 7.2.11 sources. No storage in the RAM build."""
import hashlib
import os
from pathlib import Path
import subprocess as sp
import sys
import tarfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from stage import apply, shadow, L
from port_warm import rebase

U, Y, D = [Path(os.environ[k]) for k in ('U','Y','D')]
out = D/'warm'
areas = ('init','drivers','include','kernel','block','arch/arm64','net','mm','fs')
modes = ['board','model']


def scan():
    archive = Y/'input/linux-7.2.11.tar.xz'
    want = 'fd0fc479f983a8c05313f13e9c36330fe6651cf725396748c40d5cd93fa1e6a4'
    digest = hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()
    if digest!=want:
        raise ValueError(f'check=donor value={digest} limit={want}')
    out.mkdir()
    paths = set()
    changes = {m:{} for m in modes}
    sources = {m:U/('linux-'+m) for m in modes}

    def delta(mode,name,old):
        p = sources[mode]/name
        r = sp.run(['diff','-u','--label','a/'+name if old else '/dev/null','--label','b/'+name,'-',p],
                   input=old,stdout=sp.PIPE)
        if r.returncode!=1:
            r.check_returncode()
        changes[mode][name] = r.stdout

    with tarfile.open(archive,mode='r|xz') as ar:
        for item in ar:
            if not item.isfile():
                continue
            name = item.name.split('/',1)[1]
            if not name.startswith(tuple(i+'/' for i in areas)):
                continue
            paths.add(name)
            before = ar.extractfile(item).read()
            for mode, folder in sources.items():
                if (folder/name).read_bytes()!=before:
                    delta(mode,name,before)
    for mode,folder in sources.items():
        for area in areas:
            for file in (folder/area).rglob('*'):
                name = str(file.relative_to(folder))
                if name not in paths and file.is_file() and not file.is_symlink():
                    delta(mode,name,b'')
        dest = out/('seed-'+mode)
        dest.mkdir()
        for name,data in sorted(changes[mode].items()):
            print(mode,name,len(data),flush=True)
            (dest/name.replace('/','+')).write_bytes(data)


def build(mode):
    dest = out/(mode+'-series')
    dest.mkdir()
    src = out/'src'
    src.mkdir()
    expect = {'board':'8d160163e269463f0a64b9d20e6eddc77e5e7b229df9179e12b60f5b6ee52674',
              'model':'546c1c22c76a5eb44ce9e7491b2bdb991baecb3a6ea3f16cb424c52c7eea25c5'}[mode]
    digest = hashlib.sha256()
    for patch in sorted((out/('seed-'+mode)).iterdir()):
        digest.update(patch.name.encode()+b'\0'+hashlib.sha256(patch.read_bytes()).digest())
    if digest.hexdigest()!=expect:
        raise ValueError(f'check=warm_{mode} value={digest.hexdigest()} limit={expect}')
    for patch in sorted((out/('seed-'+mode)).iterdir()):
        rel = patch.name.replace('+','/')
        name = rel.split('/')
        group = name[1] if name[0]=='drivers' else name[0]
        target = dest/(group+'.patch')
        with target.open('ab') as file:
            file.write(rebase(mode,patch,rel))
    keys = sorted(dest.glob('*.patch'))
    (dest/'series').write_text(''.join(p.name+'\n' for p in keys))
    for p in keys:
        apply(src,p.read_bytes())
    shadow(L,src)


if sys.argv[1]=='scan':
    scan()
else:
    build(sys.argv[1])

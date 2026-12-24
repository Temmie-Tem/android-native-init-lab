"""Materialize complete, ordered, private patch series and a sparse read-only-source build."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

C, K, L, B = [Path(os.environ[k]) for k in ('C','K','L','B')]
SEEDS = {
    's22':'4b818e0c074b7f35e33016acfc46c632a440e3dbd144dc7831e6addc60c4583d',
}


def shadow(a, b):
    # Only after all modifications. Never patch or build in the source tree.
    for p in a.iterdir():
        q = b/p.name
        if q.is_symlink():
            raise ValueError(f'check=shadow value={q} limit=fresh')
        if not q.exists():
            q.symlink_to(p)
        elif q.is_dir():
            shadow(p,q)


def added(path, name):
    data = path.read_bytes()
    return (b'--- /dev/null\n+++ b/'+name.encode()+b'\n@@ -0,0 +1,'+
            str(len(data.splitlines())).encode()+b' @@\n'+
            b''.join(b'+'+line for line in data.splitlines(keepends=True)))


def apply(src, patch):
    for name in re.findall(rb'^\+\+\+ b/(\S+)',patch,re.M):
        f = src/name.decode()
        f.parent.mkdir(parents=True,exist_ok=True)
        if not f.exists() and (L/name.decode()).is_file():
            shutil.copyfile(L/name.decode(),f)
    sp.run(['patch','--forward','--batch','--fuzz=0','--no-backup-if-mismatch','-p1','-s'],
           cwd=src, input=patch, check=True)


def base20():
    # Replace the three displaced files only. All other changes come directly
    # from v1.2. Rediff to remove old line numbers, offsets and overlapping edits.
    with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as temp:
        root = Path(temp)
        for p in sorted((B/'base_v1/patches').glob('0[1-4]-*.patch')):
            for part in re.split(rb'(?=^--- (?:a/|/dev/null))',p.read_bytes(),flags=re.M)[1:]:
                name = part.splitlines()[1][6:].decode()
                override = C/'s20'/(Path(name).name+'.patch')
                apply(root,override.read_bytes() if override.is_file() else part)
        chunks = []
        for f in sorted(q for q in root.rglob('*') if q.is_file()):
            name = f.relative_to(root).as_posix()
            old = L/name
            result = sp.run(['diff','-u','--label','a/'+name if old.exists() else '/dev/null',
                             '--label','b/'+name,old if old.exists() else '/dev/null',f],
                            stdout=sp.PIPE)
            if result.returncode not in (0,1):
                result.check_returncode()
            chunks.append(result.stdout)
        return b''.join(chunks)


def seed22():
    phone = 's22'
    seed = (K/'trial/evidence'/(phone[1:]+'-7.3.11.patch')).read_bytes()
    value = hashlib.sha256(seed).hexdigest()
    if value != SEEDS[phone]:
        raise ValueError(f'check={phone}_seed value={value} limit={SEEDS[phone]}')
    return seed


def stage(phone, out, model=False):
    seed = base20() if phone=='s20' else seed22()
    directory = out/('model-series' if model else 'series')
    directory.mkdir()
    src = out/'src'
    src.mkdir()
    groups = {}
    for hunk in re.split(rb'(?=^--- (?:a/|/dev/null))',seed,flags=re.M)[1:]:
        name = hunk.splitlines()[1][6:].decode()
        if phone=='s20' and name.startswith('init/') and name!='init/Makefile':
            continue
        if 'brcm80211/' in name:
            topic = '30-wireless'
        elif name.startswith('lab/'):
            topic = '40-'+name.split('/')[1]
        elif name.startswith('drivers/'):
            topic = '10-'+name.split('/')[1]
        else:
            topic = '20-'+name.split('/')[0]
        groups.setdefault(topic,bytearray()).extend(hunk)
    if phone=='s20':
        groups['50-base-v1.2'] = b''.join(added(f,'init/'+f.name)
                                            for f in sorted((B/'base_v1/init').iterdir()) if f.is_file())
        groups['51-peers'] = added(out/'candidate/peers.h','init/peers.h')
        if model:
            groups['90-fixture'] = (B/'base_v1/patches/05-fixture.patch').read_bytes()
    plan = (C/phone/'series').read_text().splitlines()
    if phone=='s20' and os.environ.get('KERNEL73_COMPARE30')=='1':
        plan.append('52-compare30.patch')
    for name in plan:
        if (C/phone/name).is_file():
            groups[name.removesuffix('.patch')] = (C/phone/name).read_bytes()
    if model:
        plan.append('90-fixture.patch')
    got = sorted(k+'.patch' for k in groups)
    if got != plan:
        raise ValueError(f'check=series value={got} limit={plan}')
    order = []
    for topic, data in sorted(groups.items()):
        file = directory/(topic+'.patch')
        file.write_bytes(data)
        order.append(file.name)
        print(file.name,len(data),flush=True)
        apply(src, data)
    (directory/'series').write_text(''.join(k+'\n' for k in order))
    shadow(L,src)


if __name__=='__main__':
    stage(sys.argv[1],Path(sys.argv[2]).resolve(),sys.argv[3:]==['model'])

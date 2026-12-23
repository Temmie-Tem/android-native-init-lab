"""Run independent, disposable S3 crashes with bounded scratch usage."""
import json
import os
import random
import subprocess as sp
import sys
from pathlib import Path
import cuts
from cuts import HERE, OLD, digest, image, require, run, check
from seed import TREE, DATA, OUT

LAB=OUT/'plant-cuts'
cuts.W=LAB
BASE=LAB/'empty.ext4'


def prepare():
    LAB.mkdir(exist_ok=True)
    init=LAB/'init'
    sp.run(['aarch64-linux-gnu-gcc','-O2','-Wall','-Werror','-static',HERE/'plant_vm.c','-o',init],check=True)
    sp.run(['file',init],check=True)
    image(LAB/'install.gz',{'init':init.read_bytes(),'disk.ko':(OLD/'vm/plain/virtio_blk.ko').read_bytes(),
                            'inventory':TREE.read_bytes()})
    if not BASE.exists():
        seed=LAB/'original'
        seed.mkdir(exist_ok=True)
        (seed/'witness').write_bytes(b'still here')
        with BASE.open('xb') as f: f.truncate(2<<30)
        sp.run(['mke2fs','-t','ext4','-qF','-b','4096','-m','0','-i','65536','-I','256','-O',
                '^orphan_file,^metadata_csum_seed,^resize_inode','-E','lazy_itable_init=1,lazy_journal_init=1,nodiscard',
                '-d',seed,BASE],check=True)


def one(name,delay=None):
    disk=LAB/(name+'.ext4')
    require(not disk.exists() and not disk.is_symlink(),'new target')
    sp.run(['cp','--sparse=always',BASE,disk],check=True)
    raw,events=run(name,'install',[(DATA,False),(disk,True)],delay)
    require('BEGIN_INSTALL' in raw and 'FAULT' not in raw,name)
    dirty,rc=check(disk,name)
    def debug(cmd):
        return sp.check_output(['debugfs','-R',cmd,disk],stderr=sp.DEVNULL)
    require(debug('cat /witness')==b'still here','original changed')
    entries=debug('ls -p /')
    final=b'/.diskroot/' in entries
    staging=b'/.s22-stage/' in entries
    require(not (final and staging),name)
    if final:
        listing=debug('ls -p /.diskroot')
        require(b'/A/' in listing and b'/B/' in listing,name)
        for role in 'AB':
            require(debug(f'cat /.diskroot/{role}/var/lib/dpkg/status')==STATUS,'package database')
    if delay is None:
        require(final and 'END_INSTALL' in events,name)
        print(events,flush=True)
        return
    result=dict(case=name,cut='END_INSTALL' not in raw,dirty=dirty,preen=rc,after=delay[0],delay=delay[1],
                stage=staging,published=final,trace_sha256=digest(LAB/(name+'.log')))
    with (LAB/'results.jsonl').open('a') as f:
        print(json.dumps(result),file=f,flush=True)
    print(result,flush=True)
    # Only the disposable copy. Keep raw console, timing and both fsck logs.
    require(disk.parent==LAB and disk.is_file() and not disk.is_symlink() and disk.stat().st_nlink==1,name)
    disk.unlink()


def campaign():
    t=dict(json.loads((LAB/'control.json').read_text()))
    rng=random.Random(20261225)
    results=LAB/'results.jsonl'
    prev=[json.loads(x) for x in results.read_text().splitlines()] if results.exists() else []
    total=sum(x['cut'] for x in prev)
    for i in range(160):
        if total>=100: return
        marker=['STEP A','STEP B','BEGIN_INSTALL','STEP B','STEP A'][i%5]
        stop='STEP B' if marker=='STEP A' else 'END_INSTALL'
        delay=rng.uniform(.001,.96)*(t[stop]-t[marker])
        name='cut-%03d'%i
        if i<len(prev):
            require(prev[i]['case']==name and prev[i]['delay']==delay,'different campaign')
            continue
        one(name,(marker,delay))
        total+=json.loads(results.read_text().splitlines()[-1])['cut']
    raise ValueError('insufficient interruptions')


if __name__=='__main__':
    import tarfile
    os.umask(0o077)
    with tarfile.open(cuts.backup()) as t:
        STATUS=t.extractfile('./var/lib/dpkg/status').read()
    for x in sys.argv[1:]:
        {'prepare':prepare,'control':lambda:one('control'),'campaign':campaign}[x]()

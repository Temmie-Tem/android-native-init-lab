"""Create faults only on temporary regular VM files, from closed model inputs."""
import hashlib
import re
import subprocess as sp
import tempfile
from pathlib import Path

CASES = {'absent':'resume_missing', 'wrong':'selector_auth', 'damaged':'selector_record', 'missing':'C_open',
         'nokeys':'operator_open', 'badkeys':'operator_auth', 'noselector':'selector_open',
         'full':'free_blocks', 'rescue':'free_blocks', 'altered':'verify_mode', 'spent':'exists'}


def mutate(model, mode, disk):
    assert mode in CASES and disk.name=='negative.raw' and disk.resolve()==disk
    assert disk.is_file() and disk.stat().st_nlink==1 and disk.stat().st_size==model.SIZE
    if mode in ('spent','absent'):return  # inspect as-is
    with tempfile.TemporaryDirectory(dir=disk.parent) as t:
        fs=Path(t)/'test.ext4'
        with fs.open('xb') as f:
            f.truncate(model.END-model.FIRST)
        model.extent_copy(disk,fs,model.FIRST,model.END,0)
        def edit(command):
            model.debug(fs,command,True)
        marker='/.diskroot/server7.live/server7.active'
        keys='/.diskroot/server7.live/server7.keys'
        if mode in ('nokeys','noselector'):
            edit('rm '+(keys if mode=='nokeys' else marker))
        elif mode in ('badkeys','wrong'):
            if mode=='badkeys':marker=keys
            old=sp.check_output(['debugfs','-R','cat '+marker,fs],stderr=sp.DEVNULL)
            assert len(old)>32
            corrupt=Path(t)/'foreign'
            corrupt.write_bytes(old[:-1]+bytes([old[-1]^1]))
            edit('rm '+marker)
            edit(f'write {corrupt} {marker}')
            edit('set_inode_field '+marker+' mode 0100600')
            edit('set_inode_field '+marker+' uid 0')
        elif mode=='damaged':
            edit('set_inode_field '+marker+' size 15')
        elif mode=='missing':
            edit('unlink /.diskroot/server7.live/C')
        elif mode in ('full','rescue'):
            if mode=='rescue':
                edit('mkdir /.diskroot/.s7-abandoned')
                edit('symlink /.diskroot/.s7-abandoned/C /missing')
            # Real f_bavail=0 without consuming a phone-sized allocation.
            edit('set_super_value r_blocks_count '+str((model.END-model.FIRST)//4096-1))
        elif mode=='altered':
            edit('set_inode_field /.diskroot/A/var/lib/dpkg/status mode 0100640')
        model.extent_copy(fs,disk,0,model.END-model.FIRST,model.FIRST)


def digest(model,disk):
    h=hashlib.sha256()
    with disk.open('rb') as f:
        for pos,data in model.sparse(f.fileno(),0,model.SIZE):
            h.update(pos.to_bytes(8,'big'))
            h.update(data)
    return h.digest()


def verify(mode,text):
    pattern=rb'RAM_FALLBACK check=([^ ]+) measured=(-?\d+) limit=(-?\d+) stage=1 errno=\d+ blocks=0'
    if mode=='rescue' and (text.count(b'VM STEP verified-A')!=1 or text.count(b'RESCUE_READ_ONLY')!=1):
        raise ValueError('unverified rescue')
    rows=re.findall(pattern,text)
    if len(rows)!=1 or rows[0][0].decode()!=CASES[mode] or b'USERSPACE' in text or b'RAM_END good=0' not in text:
        raise ValueError('check=negative measured=unexpected limit='+CASES[mode])
    return dict(mode=mode,check=CASES[mode],measured=int(rows[0][1]),limit=int(rows[0][2]),unchanged=True)

"""One-command, offline VM trial recovery after a cut. Never open a physical device."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from slot_suite import STORE,BASE,run,model,require


def recover(cut):
    require(cut.parent==STORE and cut.name.startswith('vm-cut-'),'expected a disposable cut')
    original=cut/'scratch.raw'
    require(original.is_file() and not original.is_symlink() and original.stat().st_nlink==1,'VM image')
    model.compare(BASE/'job.raw',original,False)
    p=Path(tempfile.mkdtemp(dir=STORE,prefix='vm-preen-'))
    disk=p/'scratch.raw'
    fs=p/'slice.ext4'
    model.clone(original,disk)
    with fs.open('xb') as f:f.truncate(model.END-model.FIRST)
    model.extent_copy(disk,fs,model.FIRST,model.END,0)
    with (p/'fsck.log').open('xb') as log:
        rc=sp.run(['e2fsck','-p',fs],stdout=log,stderr=sp.STDOUT).returncode
        require(rc in (0,1),f'check=preen measured={rc} limit=0,1')
        sp.run(['e2fsck','-fn',fs],stdout=log,stderr=sp.STDOUT,check=True)
    for name in ('session.closed','session.pending'):
        require('Inode:' in model.debug(fs,'stat /.diskroot/'+name),'lost '+name)
    for role in ('A','B'):
        data=model.debug(fs,'cat /.diskroot/'+role+'/var/lib/dpkg/status')
        print(role,'installed',data.count('Status: install ok installed'),'status records',data.count('Package: '))
    model.extent_copy(fs,disk,0,model.END-model.FIRST,model.FIRST)
    model.compare(original,disk,False)
    fs.unlink()
    print('offline preen',rc,'and forced check PASS',flush=True)
    try:
        return run('resume','s4-short',p)
    finally:
        disk.unlink()


if __name__=='__main__':
    os.umask(0o077)
    recover(Path(sys.argv[1]).resolve(strict=True))

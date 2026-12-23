"""Rebase the independent diskroot and PCI test modules, keeping 7.3 timeout units."""
from pathlib import Path
import hashlib
import subprocess as sp
import shutil
import os

M, L, D = [Path(os.environ[k]) for k in ('M', 'L', 'D')]
acm = M.with_name(M.name+'-acm')/'workspace/private/outputs/acm/src'
disk = M.with_name(M.name+'-diskroot')/'workspace/private/diskroot5/s4-short'
expected = {'driver':'936d50f67edcb9756e63654513a64ab644e3bc76b1ec99225085f9cf6202dbc8',
            'pci':'5762bedb32a1dffb8532aa0936900854b3f4bdb9b7304af509b93db5683fc204'}
for group in ['driver', 'pci']:
    digest = hashlib.sha256()
    out = D/'s22'/group
    out.mkdir()
    for p in sorted((disk/group).iterdir()):
        if p.name.endswith('.mod.c') or (p.suffix not in ('.h', '.inc', '.c') and p.name != 'Kbuild'):
            continue
        digest.update(p.name.encode()+b'\0'+hashlib.sha256(p.read_bytes()).digest())
        dest = out/p.name
        old = next((acm/'drivers'/sub/p.name for sub in ['ufs/host','ufs/core','phy/qualcomm']
                    if (acm/'drivers'/sub/p.name).is_file()), None)
        if old is None:
            shutil.copyfile(p,dest)
            continue
        shutil.copyfile(L/old.relative_to(acm), dest)
        delta = sp.run(['diff','-u',old,p],stdout=sp.PIPE)
        if delta.returncode == 0:
            continue
        if delta.returncode != 1:
            delta.check_returncode()
        patch = delta.stdout.replace(b' \trq->timeout = timeout;', b' \trq->timeout = msecs_to_jiffies(timeout);')
        sp.run(['patch','--forward','--batch','--fuzz=0','--no-backup-if-mismatch',dest],
               check=True,input=patch)
    if digest.hexdigest()!=expected[group]:
        raise ValueError(f'check={group} value={digest.hexdigest()} limit={expected[group]}')
    with (out/"Kbuild").open("a") as flags:
        flags.write("CFLAGS_phy-qcom-qmp-ufs.o += -I$(srctree)/drivers/phy/qualcomm\n")
sd = D/'s22/sd'
sd.mkdir()
for name in ['sd.c','sd_dif.c','sd.h','scsi_priv.h','scsi_logging.h']:
    shutil.copyfile(L/'drivers/scsi'/name,sd/name)
(sd/'Kbuild').write_text('obj-m := sd_mod.o\nsd_mod-y := sd.o sd_dif.o\n')

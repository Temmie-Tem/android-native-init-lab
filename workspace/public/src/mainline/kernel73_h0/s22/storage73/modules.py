"""Apply the unchanged server7 generator, then rebase the Linux files only."""
from paths73 import MAIN,OLD,X,digest,check
import hashlib
import shutil
import subprocess as sp
import gate
import pci, draft, pair_driver, s1, s2

SRC72=MAIN.parents[2]/'android-native-init-lab-acm/workspace/private/outputs/acm/src'
SRC73=X/'src'
WORK=X/'legacy/diskroot'
TWINS=WORK.parent/'server7-image/modules/kmod-storage'
COMMON=('gate.h','window.inc','owner.inc','lease_gate.h','pair.h','g0q_ufs_gate.h','policy.h','backup_cdb.h')


def source(folder):
    return sorted(f for f in folder.iterdir() if f.name=='Kbuild' or
                  f.suffix in ('.c','.h','.inc') and not f.name.endswith('.mod.c'))


def fingerprint(folder):
    h=hashlib.sha256()
    for f in source(folder):
        h.update(f.name.encode()+b'\0'+bytes.fromhex(digest(f)))
    return h.hexdigest()


def rebase(folder,target):
    target.mkdir(exist_ok=True)
    for f in source(folder):
        dest=target/f.name
        old=next((p for d in ('ufs/core','ufs/host','phy/qualcomm')
                  if (p:=SRC72/'drivers'/d/f.name).is_file()),None)
        if not old:
            shutil.copyfile(f,dest)
            continue
        shutil.copyfile(SRC73/old.relative_to(SRC72),dest)
        diff=sp.run(['diff','-u',old,f],stdout=sp.PIPE)
        if diff.returncode==0:
            continue
        check('diff',diff.returncode,1)
        # Context only. Keep the upstream conversion of ms to jiffies.
        changes=diff.stdout.replace(b' \trq->timeout = timeout;',b' \trq->timeout = msecs_to_jiffies(timeout);')
        sp.run(['patch','--batch','--forward','--fuzz=0','--no-backup-if-mismatch',dest],
               input=changes,check=True)
    with (target/'Kbuild').open('a') as k:
        k.write('CFLAGS_phy-qcom-qmp-ufs.o += -I$(srctree)/drivers/phy/qualcomm\n')
    print(target.name,fingerprint(folder),fingerprint(target))


def generate():
    s1.MEDIA=OLD/'l2'
    draft.MOD=pci.MOD=pair_driver.MOD=OLD/'l2ro/ufs'
    pci.SOURCE=SRC72
    s2.WORK=WORK
    WORK.mkdir(parents=True)
    TWINS.mkdir(parents=True)
    gate.special(draft.render(TWINS/'board'),False)
    pair_driver.cold(WORK/'cold')
    rebase(WORK/'cold',X/'cold')
    rebase(TWINS/'board',X/'board')
    gate.check(X/'board')
    pci.render(TWINS/'pci',True,prepare=lambda out:gate.special(out,True))
    rebase(TWINS/'pci',X/'pci')
    for name in ('s1','s2','faults'):
        adapter=WORK/('pci-'+name)
        pci.render(adapter,name!='s1',name=='faults')
        rebase(adapter,X/adapter.name)
    for f in COMMON:
        for folder in (TWINS/'board',TWINS/'pci',X/'pci'):
            check(f,digest(folder/f),digest(X/'board'/f))
    for f in ['overlay-data.h','g0q_handover.c','g0q_native_mount.h']:
        check(f,digest(TWINS/'board'/f),digest(X/'board'/f))
    sd=X/'sd'
    sd.mkdir()
    for name in ('sd.c','sd_dif.c','sd.h','scsi_priv.h','scsi_logging.h'):
        shutil.copyfile(SRC73/'drivers/scsi'/name,sd/name)
    (sd/'Kbuild').write_text('obj-m := sd_mod.o\nsd_mod-y := sd.o sd_dif.o\n')
    vm=X/'watchdog'
    vm.mkdir()
    shutil.copyfile(SRC73/'drivers/watchdog/i6300esb.c',vm/'i6300esb.c')
    (vm/'Kbuild').write_text('obj-m := i6300esb.o\n')


if __name__=='__main__':
    generate()

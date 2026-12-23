"""Render the S2 g0q source and compile objects only. No linking or packaging."""
from s1 import HERE, MOD, RO, WORK, only, require, shutil, sp
from s2 import apply


def render(target):
    target.mkdir(exist_ok=True)
    for f in MOD.iterdir():
        if (f.suffix in ('.c','.h') and not f.name.endswith('.mod.c')) or f.name=='Kbuild':
            shutil.copyfile(f,target/f.name)
    apply(target)
    # Use the same bound OF host and completed RO handover as S1. Do not
    # select by sd name or accept the first SCSI device that happens to probe.
    core=target/'ufshcd.c'
    c=only(core.read_text(),'''if (!sdev->lun && !s2_lu && !strcmp(hba->vops->name, "qemu-pci"))
        s2_lu = sdev;
    ''','')
    core.write_text(only(c,'#include "window.inc"', '''#include "window.inc"
int s2_bind_hba(struct ufs_hba *hba);
int s2_bind_hba(struct ufs_hba *hba)
{
    if (s2_lu || hba->mcq_enabled) return -EPERM;
    /* Retained to shutdown, as with the non-unloadable composite. */
    s2_lu = scsi_device_lookup(hba->host, 0, 0, 0);
    return s2_lu ? 0 : -ENODEV;
}'''))
    hand=target/'g0q_handover.c'
    data=only(hand.read_text(),'rc = g0q_native(file, until);','''rc = g0q_native(file, until);
        if (!rc) {
            extern int s2_bind_hba(struct ufs_hba *hba);
            rc = s2_bind_hba(hba);
        }''')
    hand.write_text(data)
    return target


def draft():
    target=render(WORK/'s2-objects')
    window=target/'window.inc'
    # A boot-time PID alone is not a grant. No provider of this symbol
    # exists in the draft. The objects cannot be linked into a working writer.
    window.write_text(only(window.read_text(),'if (current->pid != 1) return rc;',
        '''extern bool s2_live_owner(void);
    if (current->pid != 1 || (!sysfs_streq(val, "end") && !s2_live_owner())) return rc;'''))
    sp.run(['make','-s','-j2','-C',RO/'src',f'O={RO}/kbuild',f'M={target}',
            'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','ufshcd.o','g0q_handover.o'],check=True)
    sp.run(['aarch64-linux-gnu-gcc','-std=gnu11','-Wall','-Werror','-Wno-unused-function',
            '-O2','-c',HERE/'s2_stage.c','-o',target/'s2_stage.o'],check=True)
    require(b' U s2_live_owner' in sp.check_output(['aarch64-linux-gnu-nm',target/'ufshcd.o'])
            and not list(target.glob('*.ko')),'unsealed objects only')
    sp.run(['file',*target.glob('*.o')],check=True)


if __name__=='__main__':
    draft()

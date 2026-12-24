"""ARM64 QEMU adapter only. Share the physical reader's guarded ufshcd."""
from s1 import WORK, MOD, SOURCE, HERE, L2, kbuild, require, sha, sp, shutil, only

def render(out, writable, test=False, prepare=None):
    out.mkdir(exist_ok=True)
    for path in MOD.iterdir():
        if path.suffix in ('.c','.h') and not path.name.endswith('.mod.c'):
            shutil.copyfile(path,out/path.name)
    pci=out/'ufshcd-pci.c'
    shutil.copyfile(SOURCE/'drivers/ufs/host'/pci.name,pci)
    require(sha(pci)=='20c1db196c4ba47d90875d34fa58a7f121888f5d2a2e9cebab91bdc73bf110de','PCI drift')
    pci.write_text(only(pci.read_text(),'module_pci_driver(ufshcd_pci_driver);','''
extern int g0q_ufshcd_core_init(void);
void g0q_ufs_qcom_park(struct ufs_hba *hba);
void g0q_ufs_qcom_park(struct ufs_hba *hba) { panic("PCI quiesce failed"); }
static int __init pci_model_init(void)
{
    int rc = g0q_ufshcd_core_init();
    return rc ?: pci_register_driver(&ufshcd_pci_driver);
}
module_init(pci_model_init);'''))
    (out/'Kbuild').write_text('''obj-m := g0q_ml030.o
g0q_ml030-y := ufshcd.o ufs-sysfs.o ufs-mcq.o ufs-txeq.o ufs-debugfs.o ufshcd-pci.o
CFLAGS_ufshcd.o += -I$(src) -DG0Q_BASE_V1
''')
    if writable:
        from s2 import apply
        apply(out)
        if test:
            from s2 import faults
            faults(out)
    if prepare: prepare(out)


def module(out, writable, test=False, prepare=None):
    render(out, writable, test, prepare)
    kbuild(out)
    sp.run(['file',out/'g0q_ml030.ko'],check=True)


if __name__=='__main__':
    import sys
    require(sys.argv[1:] in (['s1'],['s2'],['faults']),'s1 or s2')
    module(WORK/('pci-'+sys.argv[1]),sys.argv[1]!='s1',sys.argv[1]=='faults')

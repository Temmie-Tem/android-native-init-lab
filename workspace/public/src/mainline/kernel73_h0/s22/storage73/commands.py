"""Run the S1/S2 command suite on both kernels using identical user space."""
from paths73 import OLD,MAIN,X,OUT,baseline,check
from pathlib import Path
import sys
import shutil
import tempfile
import virtual


def suite(version):
    check('kernel',version in ('72','73'),True)
    older=version=='72'
    image=baseline() if older else OUT/'Image'
    src=OLD/'diskroot'
    virtual.model.HOME=OLD/'l2'
    virtual.model.vm.QEMU=MAIN/'tools/qemu-arm64-10.2.1/root'
    output=X/('commands-'+version)
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=X) as tmp:
        w=virtual.WORK=Path(tmp)/'diskroot'
        w.mkdir()
        def put(file,dest):
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(file,dest)
        put(image,w/'Image')
        for name in ['probe/init','s2-init']:
            put(src/name,w/name)
        put(src/'sd/sd_mod.ko' if older else OUT/'sd_mod.ko',w/'sd/sd_mod.ko')
        for role in ('s1','s2','faults'):
            name='pci-'+role+'/g0q_ml030.ko'
            put(src/name if older else X/name,w/name)
        put(OLD/'l2ro/ufs/g0q_ml030.ko' if older else OUT/'cold.ko',w.parent/'l2ro/ufs/g0q_ml030.ko')
        boot=virtual.boot
        def run(folder,case,*args,**kwargs):
            try:
                disk,log,trace=boot(folder,case,*args,**kwargs)
                if case!='write':
                    disk.unlink()
                (folder/(case+'.other')).unlink()
                (folder/(case+'.gz')).unlink()
                return disk,log,trace
            finally:
                for suffix in ('.log','.trace'):
                    f=folder/(case+suffix)
                    if f.exists():
                        f.rename(output/f.name)
        virtual.boot=run
        # Remove each malformed sparse input once both readers have finished.
        def clone(a,b):
            if b.suffix=='.input':
                for path in Path(tmp).glob('*.input'):
                    path.unlink()
            return original(a,b)
        original=virtual.model.clone
        virtual.model.clone=clone
        virtual.suite(Path(tmp))


if __name__=='__main__':
    suite(sys.argv[1])

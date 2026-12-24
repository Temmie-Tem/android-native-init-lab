"""H0 only. Keep the server7 harness, proofs and station supervisor unchanged."""
from paths73 import MAIN,OUT,HOME,check,baseline,pins
from unittest.mock import patch
import os
import subprocess as sp
import sys
import lab,publication

def run(version,cases):
    check('version',version in ('72','73'),True)
    lab.model.vm.QEMU=MAIN/'tools/qemu-arm64-10.2.1/root'
    work=lab.WORK/('run-'+version)
    (lab.WORK/'tmp').mkdir(exist_ok=True)
    check('ram_mib',lab.MODEL.ram_mib,1536)
    lab.seed_disk(work)
    original=sp.run
    def limited(args,*a,**kw):
        if isinstance(args,list) and args[0]=="make":
            args=["-j4" if v=="-j6" else v for v in args]
        return original(args,*a,**kw)
    with patch.object(sp,"run",limited):
        lab.inputs(work)
    driver=lab.model.vm.archive
    output=sp.check_output
    kernel=baseline()
    if version=='73':
        kernel=OUT/'Image'
        pins()

    # Feed only this test invocation a different kernel. Never change a live
    # pin, phone builder, role, owner, denial, cut or success predicate.
    def select(args,*a,**kw):
        if args==[sys.executable,'-B',HOME/'timing.py','kernel']:
            return str(kernel)
        return output(args,*a,**kw)

    def archive(files):
        modules={'sd_mod.ko':'sd_mod.ko','veth':'kbuild/veth.ko',
                 'g0q_ml030.ko':'modules/pci.ko','nft_limit.ko':'kbuild/nft_limit.ko',
                 **{k:'vm/'+k+'.ko' for k in ('llc','stp','bridge')},
                 **{k+'.ko':'modules/'+k+'.ko' for k in lab.route.NAT}}
        if any(f[0]=='test-watchdog' for f in files):
            modules['test-watchdog']='vm/i6300esb.ko'
        seen=set()
        result=[]
        for name,m,data,major,minor in files:
            if name in modules:
                seen.add(name)
                if version=='73':
                    data=(OUT/modules[name]).read_bytes()
            if data.startswith(b'\x7fELF') and b'vermagic=' in data:
                check(name+' release',b'vermagic=7.'+(b'3' if version=='73' else b'2')+b'.11' in data,True)
            result.append((name,m,data,major,minor))
        check('VM_modules',sorted(seen),sorted(modules))
        return driver(result)

    with patch.object(lab.model.vm,'archive',archive),patch.object(sp,'check_output',select):
        for mode in cases:
            if mode in ('points','old'):
                with patch.object(lab,'init',lambda:None),patch.object(sys,'argv',['publication',str(work),mode]):
                    publication.main()
            else:
                if mode.startswith('heat-'):
                    check('priority',os.nice(0),0)
                lab.run(work,mode)
                if mode.startswith(('repair','heat-')):
                    (work/(mode.split('-')[0]+'.raw')).unlink()


if __name__=='__main__':
    run(sys.argv[1],sys.argv[2:])

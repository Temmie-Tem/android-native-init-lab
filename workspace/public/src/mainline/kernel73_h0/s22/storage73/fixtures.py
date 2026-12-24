"""Materialize only synthetic test inputs and the two reader prerequisites."""
from paths73 import PRIVATE,OLD,baseline,check,digest
from scripts.lab.build_inputs import resolve,materialize
import shutil
from virtual import model
import kernel_pin

def setup():
    for name,rel in [('s22-disk','.'),('s22-s1','.'),('s22-debs','debs-20261224'),
                     ('s22-net','build-inputs/net'),('s22-kbuild','l2ro'),
                     ('s22-fixture','build-inputs/l2'),('s22-restore','build-inputs/l2')]:
        materialize(resolve(name),PRIVATE/rel)
    src=OLD/'server7-image'
    dest=PRIVATE/'server7-image'
    (dest/'tmp').mkdir(exist_ok=True,parents=True)
    (dest/'leased-kernel').mkdir(exist_ok=True)
    cfg=src/'leased-kernel/.config'
    check('config72',digest(cfg),kernel_pin.CONFIG)
    shutil.copyfile(cfg,dest/'leased-kernel/.config')
    shutil.copyfile(baseline(),dest/'leased-kernel/Image')
    shutil.copytree(src/'modules',dest/'modules',dirs_exist_ok=True)
    seed,=(d for d in (OLD/'diskroot4').glob('s3-vm-*')
           if (d/'job.raw').is_file() and digest(d/'job.gz')==
           '75e23e98f0ce56884a9d5893673f73fa8a2f7545007157c6bb83bc70b796b70b')
    temp=PRIVATE/'diskroot4'/seed.name
    temp.mkdir(exist_ok=True)
    for name in ('fixture.json','nonce','job.log','map'):
        shutil.copyfile(seed/name,temp/name)
    if not (temp/'job.raw').exists():
        model.clone(seed/'job.raw',temp/'job.raw')
    # Recover the *same* model's pins from its original S3 initrd. The global
    # media directory may refer to an entirely different install.
    import sys
    sys.modules.pop("build",None)
    import s1
    ram=s1.sk.unpack((seed/'job.gz').read_bytes())
    check('seed_nonce',ram['nonce'][0]==(seed/'nonce').read_bytes(),True)
    check('seed_uuid',ram['l2.uuid'][0]==model.first(temp/'job.raw')[1128:1144],True)
    for v in ('72','73'):
        work=PRIVATE/'home-server'/('run-'+v)
        (work/'media').mkdir(parents=True,exist_ok=True)
        for name in ('uuid','pair'):
            (work/'media'/name).write_bytes(ram['l2.gpt' if name=='pair' else 'l2.uuid'][0])
        (work/'seed').write_text(str(temp))

if __name__=='__main__':
    setup()

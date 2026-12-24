"""Exercise the signed cold-b worker on a populated, writable-backed S3 model."""
from paths73 import DISK,MAIN,OLD,OUT,PRIVATE,X,baseline,check,pins
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess as sp
import sys
import tempfile
import virtual
from read_pair import record


def run():
    pins()
    virtual.model.vm.QEMU=MAIN/'tools/qemu-arm64-10.2.1/root'
    work=PRIVATE/'home-server/run-72'
    seed=Path((work/'seed').read_text())
    check('seed_parent',seed.parent,PRIVATE/'diskroot4')
    facts=json.loads((seed/'fixture.json').read_bytes())
    nonce=(seed/'nonce').read_bytes()
    for v in ('72','73'):
        with tempfile.TemporaryDirectory(dir=PRIVATE/'diskroot3') as tmp:
            f=Path(tmp)
            virtual.WORK=f
            shutil.copyfile(baseline() if v=='72' else OUT/'Image',f/'Image')
            for name in ['nonce','fixture.json']:
                shutil.copyfile(seed/name,f/name)
            sp.run([sys.executable,'-B',DISK/'pair_fixture.py',f,'fast'],check=True)
            root=OLD/'diskroot' if v=='72' else X
            sd=root/'sd/sd_mod.ko' if v=='72' else OUT/'sd_mod.ko'
            blobs={'sd_mod.ko':sd.read_bytes(),'g0q_ml030.ko':(root/'pci-s1/g0q_ml030.ko').read_bytes(),
                   'init':(f/'cold').read_bytes(),'wifi.key':bytes(32),'nonce':nonce,
                   'l2.uuid':(work/'media/uuid').read_bytes(),'l2.gpt':(work/'media/pair').read_bytes()}
            _,log,trace=virtual.boot(f,'cold',seed/'job.raw',{},'s2',fixture_blobs=blobs)
            for ext in ('.log','.trace'):
                shutil.copyfile(f/('cold'+ext),X/('witness-'+v+ext))
            check('backend',virtual.verify_trace(trace,False),(0,0,0))
            row=record(log,bytes(32),re.search('VM id=(.*)',log)[1],'cold',facts,hashlib.sha256(nonce).hexdigest())
            print(v,'signed cold',row['scsi_reads'],row['writes'],row['flushes'])


if __name__=='__main__':
    run()

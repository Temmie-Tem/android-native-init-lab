"""Test the actual paired worker and driver on two independent writable-backed virtual UFS LUs."""
import hashlib
import json
import os
import sys
import subprocess as sp
from pathlib import Path
import tempfile
from virtual import model, WORK, boot, verify_trace, require, fixture, DATA, commitment, HERE

OUT=WORK.parent/'diskroot2'

def test(speed):
    out=Path(tempfile.mkdtemp(dir=OUT,prefix='pair-vm-'))
    print(out,flush=True)
    base,pins=fixture(out)
    nonce=os.urandom(64)
    (out/'nonce').write_bytes(nonce)
    facts=dict(lib_inode=int.from_bytes(pins['dir'],'little'),map_sha256=commitment(pins).hex())
    for k,v in zip(('os_release','status','dpkg'),DATA.values()):
        facts[k+'_sha256']=hashlib.sha256(v).hexdigest()
    (out/'fixture.json').write_text(json.dumps(facts))
    sp.run([sys.executable,'-B',HERE/'pair_fixture.py',out,speed],check=True)
    def run(name,disk,role,expected,challenge=nonce):
        mod=(OUT/'pci-write' if role=='write' else WORK/'pci-s1')/'g0q_ml030.ko'
        inputs={'sd_mod.ko':(WORK/'sd/sd_mod.ko').read_bytes(),'g0q_ml030.ko':mod.read_bytes(),
                'init':(out/role).read_bytes(),'wifi.key':bytes(32),'l2.gpt':pins['pair'],
                'l2.uuid':pins['uuid'],'nonce':challenge}
        write=role=='write' and not expected
        after,log,trace=boot(out,name,disk,pins,'s2','W' if write else 'R',fixture_blobs=inputs)
        events=verify_trace(trace,write) if 'ufs_exec_scsi_cmd' in trace else None
        require('VM s2-status='+str(expected)+'\n' in log and 'VM end '+str(int(bool(expected))*256)+'\n' in log,name)
        require(events is not None or name=='bad-nonce',name)
        if not expected:
            print(name,events,flush=True)
        return after
    if speed=='withdrawn':
        run('withdrawn',base,'write',117)
        print('WITHDRAWN PASS')
        return
    require(speed in ('fast','real'),'speed')
    written=run('write',base,'write',0)
    model.extracted(out,written)
    run('cold',written,'cold',0)
    if speed=='fast':
        run('pre',base,'cold',116)
        run('replay',written,'write',116)
        run('bad-nonce',written,'cold',116,os.urandom(64))
        for case in ('disk-guid','moved','smaller','guid','backup-crc','dirty'):
            other=out/(case+'-input')
            model.clone(base,other)
            if case=='dirty':
                with other.open('r+b') as f:
                    f.seek(model.FIRST+1120)
                    b=f.read(1)[0]
                    f.seek(-1,1)
                    f.write(bytes([b|4]))
            else:
                model.edit_table(other,case)
            run(case,other,'write',117 if case=='dirty' else 116)
    print('PAIR PASS')

if __name__=='__main__':
    os.umask(0o077)
    test(sys.argv[1])

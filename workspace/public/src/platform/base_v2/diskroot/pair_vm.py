"""Test the actual paired worker and driver on two independent writable-backed virtual UFS LUs."""
import hashlib
import json
import os
import re
from read_pair import record,Refusal
import sys
import subprocess as sp
from pathlib import Path
import tempfile
from virtual import model, WORK, boot, verify_trace, require, fixture, DATA, commitment, HERE

OUT=WORK.parent/'diskroot3'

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
        if speed=='profile':
            inputs['sd_mod.ko']=(out/'hint-sd/sd_mod.ko').read_bytes()
        if name in ('gd','bd','late'):
            inputs[name]=b''
        write=role=='write' and not expected
        after,log,trace=boot(out,name,disk,pins,'s2','W' if write else 'R',fixture_blobs=inputs)
        if speed=='profile':
            require('VM hints 4096 524288' in log,'wrong hint profile')
        if name=='drain-stop':
            trace,n=re.subn(r'^ufs_exec_scsi_cmd slot \d+, lun 0x0+, opcode 0x35.*$','',trace,flags=re.M)
            require(n==1,'exactly one initial LU0 flush required')
        events=verify_trace(trace,write) if 'ufs_exec_scsi_cmd' in trace else None
        require('VM s2-status='+str(expected)+'\n' in log and 'VM end '+str(int(bool(expected))*256)+'\n' in log,name)
        require(events is not None or name=='bad-nonce',name)
        if expected:
            try:
                record(log,bytes(32),re.search('VM id=(.*)',log)[1],role,facts,hashlib.sha256(nonce).hexdigest())
            except Refusal as e:
                row=e.observation
                why={'gd':19,'bd':19,'late':22,'withdrawn':20,'drain-stop':25,'dirty':9,'smaller':45,
                     'pre':13,'replay':10,'bad-nonce':3}.get(name,8)
                require(row['errno']==expected and row['reason']==why,name)
                if role=='write':
                    w=row['window']
                    require(row['samples']==3 and w and w['sent']==w['flushes']==int(name=='drain-stop') and
                            not w['blocks'] and
                            w['kernel']=={'gd':101,'bd':101,'late':103}.get(name,0),name)
                print(name,row['check'],row['window'],flush=True)
            else:
                raise ValueError('missing refusal')
        else:
            print(name,events,flush=True)
        return after
    if speed=='guard':
        for name in ('gd','bd','late'):
            run(name,base,'write',117 if name=='late' else 6)
        print('GUARD PASS')
        return
    if speed in ('withdrawn','drain-stop'):
        run(speed,base,'write',117)
        print(speed,'PASS')
        return
    require(speed in ('fast','real','profile'),'speed')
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

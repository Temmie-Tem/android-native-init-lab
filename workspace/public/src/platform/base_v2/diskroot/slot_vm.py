"""Real UFS PCI integration on a private two-LU model with an installed Debian seed."""
from pathlib import Path
import json
import os
import re
import subprocess as sp
import sys
import tempfile
from virtual import HERE,WORK,require,boot,verify_trace,model

ROOT=WORK.parent/'diskroot4'
LAB=ROOT/'media'


def trial(profile,mode,donor=None):
    require(profile in ('s3','s4-short','s4-long'),'unknown VM role')
    if donor:
        require(donor.parent==ROOT and (donor/'job.raw').is_file() and
                not (donor/'job.raw').is_symlink(),'expected VM seed')
    out=Path(tempfile.mkdtemp(dir=ROOT,prefix=profile+'-vm-'))
    print(out,flush=True)
    seed=json.loads((ROOT/'post.json').read_text())['census']
    facts=seed|json.loads((LAB/'model.json').read_text())
    disk=LAB/'clean.raw'
    if donor:
        disk=donor/'job.raw'
        facts['map_sha256']=(json.loads((donor/'fixture.json').read_text())['map_sha256']
             if profile!='s3' and donor.name.startswith('s4-') else (donor/'map').read_text())
    terminal=mode in ('terminal','early')
    if mode=='tamper':
        require(profile.startswith('s4-') and donor is not None,'tamper requires terminal output')
        new=out/'changed.raw'
        fs=out/'scratch.ext4'
        model.clone(disk,new)
        with fs.open('xb') as f: f.truncate(model.END-model.FIRST)
        model.extent_copy(disk,fs,model.FIRST,model.END,0)
        demo='/.diskroot/B/home/lab/vm-demo'
        require('saved' in model.debug(fs,'cat '+demo),'home file missing')
        model.debug(fs,'rm '+demo,True)
        model.check_fs(fs)
        model.extent_copy(fs,new,0,model.END-model.FIRST,model.FIRST)
        disk=new
    if mode=='wrong': facts['map_sha256']='0'*64
    (out/'fixture.json').write_text(json.dumps(facts))
    nonce=(LAB/'nonce').read_bytes()
    (out/'nonce').write_bytes(nonce)
    sp.run([sys.executable,'-B',HERE/'pair_fixture.py',out,profile,*([mode] if terminal or mode=='connect' else [])],check=True)
    blobs={'init':(out/'write').read_bytes(),'inventory':(ROOT/'inventory').read_bytes(),
           'sd_mod.ko':(WORK/'sd/sd_mod.ko').read_bytes(),'wifi.key':bytes(32),
           'g0q_ml030.ko':((ROOT if profile=='s3' else ROOT.parent/'diskroot5')/profile/'pci/g0q_ml030.ko').read_bytes(),
           'l2.gpt':(LAB/'pair').read_bytes(),'l2.uuid':(LAB/'uuid').read_bytes(),'nonce':nonce}
    if mode=='bad-inventory': blobs['inventory']=bytes(len(blobs['inventory']))
    if mode=='bad-nonce': blobs['nonce']=os.urandom(64)
    if profile!='s3':
        from service_vm import overlay
        blobs.update(overlay('terminal' if terminal else mode))
    if terminal:
        sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s',HERE/'slots/client.c','-o',out/'client'],check=True)
        sp.run(['file',out/'client'],check=True)
        blobs['s4/apt']=blobs['slot-enter']=(out/'client').read_bytes()
    write=terminal or mode in ('install','apt','use','connect')
    _,raw,trace=boot(out,'job',disk,{},'s2','W' if write else 'R',fixture_blobs=blobs,timeout=1300)
    if mode=='connect':
        import io
        from slots import mirror
        class Reader(io.BytesIO):
            recv=io.BytesIO.read
        hello=re.search(r'APT_HELLO ([0-9a-f]+)',raw)
        require(hello,'check=apt_hello measured=0 expected=1')
        wire=Reader(bytes.fromhex(hello[1]))
        mirror.request(wire)
        mirror.hello(wire)
        require(not wire.read() and 'TLS_REFUSED' in raw,'Debian TLS fail-closed')
        print('Real apt CONNECT, SNI and unsuccessful handshake PASS')
    if terminal: require('VM shell PASS' in raw,'terminal')
    if mode=='bad-nonce':
        require('ufs_exec_' not in trace and 'blk_co_pwritev' not in trace,'nonce mismatch reached storage')
        events=(0,0,0)
    else:
        events=verify_trace(trace,write)
    print('trace',events,flush=True)
    from slot_read import record
    result=record(raw,bytes(32),re.search('VM id=(.*)',raw)[1],facts,nonce,profile,vm=True)
    print({k:v for k,v in result.items() if k!='post'},flush=True)
    if mode=='early':
        require(result['check']=='walk_stop' and result['ro']==[7,4,7] and result['pending']==0
                and tuple(result[k] for k in ('sent','blocks','flushes'))==events,'early drain')
    elif write:
        require(not result['errno'] and tuple(result[k] for k in ('sent','blocks','flushes'))==events,'counter mismatch')
        (out/'map').write_text(result['post'])
    else:
        if mode in ('tamper','tamper-http'): require(result['check']=='closed_match','wrong refusal')
        require(result['errno'] and events==(0,0,0),'expected refusal')
    print('PASS')
    return out


if __name__=='__main__':
    os.umask(0o077)
    trial(*sys.argv[1:3],Path(sys.argv[3]) if len(sys.argv)>3 else None)

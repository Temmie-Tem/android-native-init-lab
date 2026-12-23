"""Cut real QEMU UFS during guest apt, recover only disposable media, try the same boot."""
import fcntl
import json
import os
from pathlib import Path
import random
import re
import selectors
import subprocess as sp
import sys
import tempfile
import time
from slot_vm import ROOT, model, require, WORK
from slot_read import record


def launch(image,disk,log,target=None,delay=0):
    lock=Path(os.environ['VM7_LOCK'])
    require(lock.is_absolute() and lock.is_file() and lock.name=='vm7.lock','lock')
    require(disk.is_file() and disk.parent==log.parent and disk.name=='scratch.raw','fixture')
    q=model.vm.retained_qemu()
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2',
          '-m','1024','-nodefaults','-no-reboot','-display','none','-serial','stdio','-monitor','none',
          '-nic','none','-audio','none','-kernel',WORK/'Image','-initrd',image,
          '-append','console=ttyAMA0 rdinit=/init panic=1 loglevel=8','-device','ufs,id=testufs,mcq=off',
          '-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback','-device','ufs-lu,drive=d0,lun=0']
    with lock.open() as gate,log.open('xb',buffering=0) as out,selectors.DefaultSelector() as sel:
        fcntl.flock(gate,fcntl.LOCK_EX)
        with sp.Popen(args,env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C'),
                      stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT) as p:
            sel.register(p.stdout,selectors.EVENT_READ)
            try:
                deadline=time.monotonic()+600
                text=b''
                while sel.select(max(0,deadline-time.monotonic())):
                    data=os.read(p.stdout.fileno(),8192)
                    if not data: break
                    out.write(data)
                    text+=data
                    if target and target.encode() in text:
                        time.sleep(delay/1000)
                        p.kill()
                        require(p.wait()==-9,'missed cut')
                        return
                require(not target and p.wait(3)==0,'boot or target')
                return text.decode(errors='replace')
            finally:
                if p.poll() is None: p.kill()
                p.wait()


def run(donor,vm,cases):
    require(donor.parent==vm.parent==ROOT and vm.name.startswith('s4-short-vm-'),'fixture')
    out=Path(tempfile.mkdtemp(dir=ROOT,prefix='service-cuts-'))
    print(out,flush=True)
    disk,fs=out/'scratch.raw',out/'slice.ext4'
    orig,image=donor/'job.raw',vm/'job.gz'
    facts=json.loads((vm/'fixture.json').read_text())
    rng=random.Random(240427)
    stages=['BEGIN_INSTALL','Running dpkg','Preparing tree','Unpacking tree','Installing tree',
            'Preparing to configure','Configuring tree','Installed tree']
    for i in range(cases):
        marker=stages[i%len(stages)]
        delay=rng.randrange(1,80)
        model.clone(orig,disk)
        launch(image,disk,out/f'{i}.log',marker,delay)
        model.compare(orig,disk,False)
        with fs.open('xb') as f: f.truncate(model.END-model.FIRST)
        model.extent_copy(disk,fs,model.FIRST,model.END,0)
        with (out/f'{i}.check').open('xb') as log:
            status=sp.run(['e2fsck','-p',fs],stdout=log,stderr=sp.STDOUT).returncode
        require(status in (0,1),'repair')
        model.check_fs(fs)
        require('Inode:' in model.debug(fs,'stat /.diskroot/session.pending'),'missing pending')
        state='present' if 'Inode:' in model.debug(fs,'stat /.diskroot/A/usr/bin/tree') else 'absent'
        model.extent_copy(fs,disk,0,model.END-model.FIRST,model.FIRST)
        fs.unlink()
        ref=out/'before.raw'
        model.clone(disk,ref)
        text=launch(image,disk,out/f'{i}.fallback')
        model.compare(ref,disk,True)
        r=record(text,bytes(32),re.search('VM id=(.*)',text)[1].strip(),facts,(vm/'nonce').read_bytes(),'s4-short',vm=True)
        require('VM end 256' in text and r['errno'] and r['check']=='exists' and r['sent']==0 and r['phase']<4,'fallback')
        row=dict(i=i,stage=marker,ms=delay,fsck=status,tree=state,check=r['check'],sent=r['sent'])
        with (out/'results.jsonl').open('a') as f: print(json.dumps(row),file=f)
        print(row,flush=True)
        ref.unlink()
        disk.unlink()


if __name__=='__main__':
    os.umask(0o077)
    run(*(Path(v).resolve(strict=True) for v in sys.argv[1:3]),int(sys.argv[3]))

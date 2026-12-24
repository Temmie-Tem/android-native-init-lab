"""Isolated QEMU lab. One machine, one run, automatic restart or fail closed.
No physical storage, grant, network, station or reset interface."""
import argparse
import fcntl
import hmac
import json
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import time

import lab
from lab import MODEL, HERE, require


def inject(work):
    """Only called for the opt-in synthetic profile, never by phone.py."""
    require(work.parent==lab.WORK and work.resolve()==work,'VM root')
    def edit(name,old,new):
        p=work/name
        s=p.read_text()
        require(s.count(old)==1,'adapter point '+name)
        p.write_text(s.replace(old,new))
    with (work/'model.h').open('a') as f:
        f.write('#define VM_TICKET 1\n')
    edit('operate.inc','if ((rc=vm_permit()))','if ((rc=lab_permit()))')
    edit('runtime.inc','#include "enroll.inc"',
         '#include "enroll.inc"\n'+(HERE/'continuation.inc').read_text())
    edit('runtime.inc','EQ(replay,!strcmp(mode,"recover"));','EQ(replay,restarted);')
    edit('runtime.inc','if (S7_CUT) {','if (ticket_ready(parent)) return EIO;\n    if (!restarted) {')
    edit('runtime.inc','int good=cycle(mode,0);','int good=cycle(restarted?"offline":mode,0);')


def ticket(secret,binding,start):
    # Simulated firmware starts with a single short synthetic consent.
    body=struct.pack('<4IQQ32s64x',1,41,MODEL.blocks,MODEL.flushes,start,start+MODEL.lease_seconds,binding)
    return body+hmac.digest(secret,body,'sha256')


def evidence(raw,events):
    require([e['data']['action'] for e in events if e.get('event')=='WATCHDOG']==['reset'],'watchdog action')
    require([e['data']['reason'] for e in events if e.get('event')=='RESET']==['guest-reset'],'one reset')
    require([e.get('event') for e in events if e.get('event') in ('WATCHDOG','RESET','SHUTDOWN')]==
            ['WATCHDOG','RESET','SHUTDOWN'],'watchdog then reset then shutdown')
    require([e['data']['reason'] for e in events if e.get('event')=='SHUTDOWN']==['guest-shutdown'],'end')
    ordered=['SUPERVISOR phase=cut','LAB_TERM portion=1','LAB_ARMED witness_synced=1',
             'VM_CUT_COMMITTED','SIGNED_INDEX_OK','KERNEL_PIN_OK','Unpacking tree','VM_EXPIRY armed_s=',
             'SUPERVISOR phase=cut','TICKET_SPENT no_station=1 wlan=down','LAB_TERM portion=2',
             'EXT4-fs (sda41): recovery complete','GATED_MOUNT rw replay=1','ROOT_C created=0',
             'LAB_WITNESS_OK same_generation=1','USERSPACE offline pid1=systemd','ISOLATION_OK',
             'SERVER_READY offline','SYSTEMD_STOP reaped=1 status=0','GATE_CLOSED ','RAM_END good=1']
    rest=raw
    for stamp in ordered:
        pos=rest.find(stamp.encode())
        require(pos>=0,'check='+stamp+' measured=missing limit=ordered')
        rest=rest[pos+len(stamp):]
    for label in (b'REFUSE',b'RAM_FALLBACK',b'RECOVERY_BEGIN',b'CHECK command_line=',b'REJOIN link=up'):
        require(label not in raw,'check=unexpected measured='+label.decode()+' limit=absent')
    require(raw.count(b'SUPERVISOR phase=')==2 and raw.count(b'LAB_ARMED ')==1 and
            raw.count(b'TICKET_SPENT ')==1 and raw.count(b'GATE_CLOSED ')==1,'single restart')
    a,b=map(int,re.findall(rb'LAB_TERM portion=\d remaining=(\d+)',raw))
    require(45000<b<a<=MODEL.lease_seconds*1000,'lease conservation')
    blocks,flushes=re.findall(rb'GATE_CLOSED commands=\d+ blocks=(\d+) flushes=(\d+) pending=0 denied=0',raw)[0]
    require(0<int(blocks)<=MODEL.blocks and 0<int(flushes)<=MODEL.flushes,'replay caps')
    return dict(remaining_ms=[a,b],blocks=int(blocks),flushes=int(flushes))


def run(work):
    require(work.resolve()==work and work.parent==lab.WORK and work.name.startswith('run-'),'model folder')
    seed=lab.seed_disk(work)
    disk=work/'ufs.raw'
    require(disk.is_file() and disk.resolve()==disk and disk.stat().st_nlink==1 and
            disk.stat().st_size==lab.model.SIZE and (work/'init.json').is_file(),'lab.py init first')
    receipt=json.loads((work/'init.json').read_bytes())
    init=max(work.glob('init-*.log')).read_bytes()
    require(receipt['outside_extent_unchanged'] and receipt['console_sha256']==lab.sha(init) and
            receipt['boot_sha256']==lab.sha((work/'boot.cpio').read_bytes()),'pristine init proof')
    lab.proof.verify('init',init,MODEL)
    secret,binding=lab.archive(work,'cut',seed.parent,continuation=True)
    kernel=Path(sp.check_output([sys.executable,'-B',HERE/'timing.py','kernel'],text=True).strip())
    require(receipt['kernel_sha256']==lab.sha(kernel.read_bytes()),'same guest kernel')
    q=lab.model.vm.retained_qemu()
    session=work/('once-'+str(time.time_ns()))
    session.mkdir()
    print(session,flush=True)
    reg=session/'register'
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2',
          '-m',str(MODEL.ram_mib-1),'-nodefaults','-display','none','-serial','file:guest.log','-monitor','none',
          '-nic','none','-device','virtio-rng-pci','-audio','none','-kernel',kernel,'-initrd',work/'boot.cpio',
          '-append','console=ttyAMA0 rdinit=/init loglevel=5 lab=cut','-rtc','base=utc,clock=rt',
          '-device','ufs,id=testufs,mcq=off','-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback',
          '-device','ufs-lu,drive=d0,lun=0','-device','i6300esb','-action','watchdog=reset','-qmp','stdio',
          '-object','memory-backend-file,id=nv,share=on,mem-path=register,size=1M','-device','ivshmem-plain,memdev=nv']
    env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=os.environ['TMPDIR'])
    with Path(os.environ['VM7_LOCK']).open() as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with reg.open('xb') as f:
            f.write(ticket(secret,binding,int(time.time())))
            f.truncate(1<<20)
        try:
            with (session/'events.log').open('xb') as log,(session/'error.log').open('xb') as err:
                sp.run(args,cwd=session,env=env,timeout=300,check=True,stdout=log,stderr=err,
                       input=b'{"execute":"qmp_capabilities"}\r\n')
            require(reg.read_bytes()[:4]==bytes(4),'consumed')
        finally:
            reg.unlink()
    lab.model.compare(seed,disk,False)
    raw=(session/'guest.log').read_bytes()
    result=evidence(raw,[json.loads(line) for line in (session/'events.log').read_bytes().splitlines()])
    result.update(guest=lab.sha(raw),outside_unchanged=True,kernel=lab.sha(kernel.read_bytes()),
                  image=lab.sha((work/'boot.cpio').read_bytes()))
    (session/'proof.json').write_text(json.dumps(result,sort_keys=True)+'\n')
    print('model one restart PASS',result,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-one-restart',action='store_true',required=True)
    p.add_argument('work',type=Path)
    opts=p.parse_args()
    lab.init()
    run(opts.work)

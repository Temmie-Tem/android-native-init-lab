"""Private, sparse GPT copies on QEMU UFS PCI. Never pass a host block device."""
import errno
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import tempfile
import uuid

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'l2'),str(HERE.parent/'l2/ro')]
import storage_vm as model
from storage_vm import require
from vm_ro import DATA
WORK=model.HOME.parent/'diskroot'


def fixture(out):
    disk,pins=model.fixture(out)
    fs=out/'clean.ext4'
    for path in ['usr','usr/bin','usr/lib','etc','var/lib/dpkg']:
        model.debug(fs,'mkdir /'+path,True)
    for path,data in DATA.items():
        (out/'content').write_bytes(data)
        model.debug(fs,f'write {out}/content /{path}',True)
    model.debug(fs,'symlink /etc/os-release ../usr/lib/os-release',True)
    model.check_fs(fs)
    model.extent_copy(fs,disk,0,model.END-model.FIRST,model.FIRST)
    pins['first']=model.first(disk)
    return disk,pins


def boot(out,case,orig,pins,stage,mode='R',mcq=False,fixture_blobs=None,timeout=85):
    rw=stage in ('s2','faults')
    disk=out/(case+'.raw')
    model.clone(orig,disk)
    files=[(n,stat.S_IFDIR|0o755,b'',0,0) for n in ('dev','sys','proc','l2','run')]
    files.append(('dev/console',stat.S_IFCHR|0o600,b'',5,1))
    if fixture_blobs is not None:
        blobs=fixture_blobs
    else:
        mod=(WORK.parent/'l2ro/ufs' if stage=='board' else WORK/('pci-'+stage))/'g0q_ml030.ko'
        if rw and mode=='V':
            mod=WORK/'pci-s1/g0q_ml030.ko'
        blobs={'sd_mod.ko':(WORK/'sd/sd_mod.ko').read_bytes(), 'g0q_ml030.ko':mod.read_bytes()}
        if rw:
            blobs.update(pins,mode=mode.encode(),init=(WORK/'s2-init').read_bytes())
            blobs.setdefault('map',commitment(pins))
        else:
            blobs.update({'init':(WORK/'probe/init').read_bytes(),'wifi.key':bytes(32),
                          'l2.gpt':pins['pair'],'l2.uuid':pins['uuid']})
    if 's4/apt.conf' in blobs:
        files.extend((n,stat.S_IFDIR|0o755,b'',0,0) for n in ('s4','s4/empty'))
    files.extend((n,stat.S_IFREG|(0o555 if n.startswith('s4/') or n=='slot-enter' else 0o500),b,0,0) for n,b in blobs.items())
    image=out/(case+'.gz')
    image.write_bytes(model.vm.archive(files))
    q=model.vm.retained_qemu()
    log=out/(case+'.log')
    trace=out/(case+'.trace')
    args=['-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2','-m','1024',
          '-nodefaults','-no-reboot','-display','none','-serial','stdio','-monitor','none',
          '-nic','none','-audio','none','-kernel',WORK/'Image','-initrd',image,
          '-append','console=ttyAMA0 rdinit=/init panic=1 loglevel=8',
          '-device','ufs,id=testufs,mcq='+('on' if mcq else 'off'),
          '-D',trace,'-trace','enable=ufs_*','-trace','enable=blk_co_pwritev']
    second=out/(case+'.other')
    model.clone(orig,second)
    for i,path in enumerate((disk,second)):
        require(path.is_file() and path.resolve().parent==out,'not a disposable fixture')
        args+=['-drive',f'if=none,id=d{i},file={path},format=raw,cache=writeback',
               '-device',f'ufs-lu,drive=d{i},lun={i}']
    lock=Path(os.environ['VM7_LOCK'])
    require(lock.is_absolute() and lock.name=='vm7.lock' and lock.is_file(),'vm7 lock required')
    with log.open('xb') as f:
        sp.run(['flock','-w','3600',lock,'timeout','-k','3',str(timeout),q/'usr/bin/qemu-system-aarch64',*args],
               env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C'),
               stdin=sp.DEVNULL,stdout=f,stderr=sp.STDOUT,timeout=3610+timeout,check=True)
    model.compare(orig,second,True)
    model.compare(orig,disk,not (rw and mode=='W'))
    text=log.read_text(errors='replace')
    print(case,[x for x in text.splitlines() if x.startswith(('RO end','L2 done','L2 FAIL','CHECK '))])
    return disk,text,trace.read_text()



def commitment(pins):
    return hashlib.sha256(b''.join(pins[k] for k in ('first','itable','inode8','leaf','journal'))).digest()


def verify_trace(trace,writable):
    commands=[(int(lun,16),int(op,16)) for lun,op in re.findall(
        r'ufs_exec_scsi_cmd slot \d+, lun (0x\w+), opcode (0x\w+)',trace)]
    queries=[int(v,16) for v in re.findall(r'ufs_exec_query_cmd slot \d+, opcode (0x\w+)',trace)]
    require(queries and set(queries)<={1,3,5,6} and (0,0x28) in commands and
            (1,0x12) in commands,'no UFS data or LU1 discovery')
    writes=flushes=0
    for lun,op in commands:
        if op in (0,3,0x12,0x1a,0x25,0x5a,0x9e,0xa0):
            continue
        require(lun==0,'other LU I/O')
        if op in (8,0x28,0x88):
            continue
        require(writable and op in (0x2a,0x8a,0x35,0x91),'forbidden doorbell')
        if op in (0x2a,0x8a):
            writes+=1
        else:
            flushes+=1
    blocks=0
    for line in trace.splitlines():
        if not line.startswith('blk_co_pwritev '):
            continue
        off,n=map(int,re.search(r'offset (\d+) bytes (\d+)',line).groups())
        require(writable and n and off%4096==n%4096==0 and
                model.FIRST<=off<off+n<=model.END,'backend extent')
        blocks+=n//4096
    if writable:
        require(writes and flushes and blocks,'unobserved writes or flushes')
    return writes+flushes,blocks,flushes


def suite(out):
    from read_s1 import record
    base,pins=fixture(out)
    def census(name,source,rc,stage='s1',mcq=False):
        _,log,trace=boot(out,name,source,pins,stage,mcq=mcq)
        if stage=='board':
            require('ufs_exec_' not in trace and 'Unknown symbol' not in log,'wrong platform or ABI')
        else:
            verify_trace(trace,False)
        boot_id,=re.findall(r'^VM id=(\S+)',log,re.M)
        obs=record(log,bytes(32),boot_id)
        require('RO end '+str(rc)+'\n' in log and obs['errno']==rc,'wrong census status')
        if rc:
            return
        for name,data in zip(('os_release','status','dpkg'),DATA.values()):
            require(obs[name+'_sha256']==hashlib.sha256(data).hexdigest(),'file drift')
        expected=commitment(pins)
        require(expected.hex()==obs['map_sha256'] and obs['available_bytes'] and
                obs['lib_inode']==int.from_bytes(pins['dir'],'little'),'S1 map or space')
        for text,key,ident in [(log,bytes([1])*32,boot_id),(log,bytes(32),str(uuid.UUID(int=0))),
                (log.replace('s1-5=','s1-5=1'),bytes(32),boot_id),(log+'\nBV2 L2 s1-0=00',bytes(32),boot_id)]:
            try:
                record(text,key,ident)
            except ValueError:
                continue
            raise ValueError('foreign record accepted')

    census('census',base,0)
    census('adapter',base,errno.ENODEV,'board')
    for name in ('disk-guid','moved','smaller','guid','backup-crc'):
        disk=out/(name+'.input')
        model.clone(base,disk)
        model.edit_table(disk,name)
        census('read-'+name,disk,errno.ESTALE)
        _,log,trace=boot(out,'open-'+name,disk,pins,'s2','D')
        require('L2 done 116 0 0 0 0 0 0 0\n' in log,'wrong disk admitted')
        verify_trace(trace,False)
    for name in ('dirty','journal'):
        disk=out/(name+'.input')
        model.clone(base,disk)
        with disk.open('r+b') as f:
            pos=model.FIRST+(1120 if name=='dirty' else int.from_bytes(pins['journal'],'little')*4096+31)
            f.seek(pos)
            value=f.read(1)[0]
            f.seek(pos)
            f.write(bytes([value|(4 if name=='dirty' else 1)]))
        census(name,disk,errno.EUCLEAN)
    for mode in 'XGPLUFT':
        _,log,trace=boot(out,'deny-'+mode,base,pins,'faults',mode)
        verify_trace(trace,False)
        row,=re.findall('^L2 done (.*)$',log,re.M)
        rc,sent,blocks,flushes,denied,pending,failed,refused=map(int,row.split())
        require(rc==errno.EPERM and not (sent or blocks or flushes or pending) and
                (refused if mode in 'UF' else denied) and bool(failed)==(mode=='T'),'fault not exercised')
    transaction(out,base,pins)


def transaction(out,base,pins):
    _,log,trace=boot(out,'wrong-map',base,pins,'s2','M')
    require('L2 done 117 0 0 0 0 0 0 0\n' in log,'map mismatch')
    verify_trace(trace,False)
    disk,log,trace=boot(out,'write',base,pins,'s2','W')
    sent,blocks,flushes=verify_trace(trace,True)
    require(f'L2 done 0 {sent} {blocks} {flushes} 0 0 0 0\n' in log,'unmatched submissions')
    model.extracted(out,disk)
    cold=dict(pins,first=model.first(disk))
    post,=re.findall(r'^S2 post ([0-9a-f]{64})$',log,re.M)
    require(commitment(cold).hex()==post and post!=commitment(pins).hex(),'stale post-release map')
    cold['map']=bytes.fromhex(post)
    _,log,trace=boot(out,'cold',disk,cold,'s2','V')
    verify_trace(trace,False)
    require('L2 done 0 closed\n' in log and 'S2 post '+post in log,'cold read')
    print('PASS',sent,blocks,flushes,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    out=Path(tempfile.mkdtemp(dir=WORK,prefix='suite-'))
    print(out,flush=True)
    if sys.argv[1:]==['transaction']:
        transaction(out,*fixture(out))
    else:
        suite(out)

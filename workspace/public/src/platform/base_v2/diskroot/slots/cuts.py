"""Offline, networkless ARM64 A/B restore and randomized power interruption."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import random
import re
import selectors
import shutil
import subprocess as sp
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'l2/export'))
import receive
from restore import model, image, require, manifest
PRIVATE=model.HOME.parent
LAB=PRIVATE.parents[1]
L=LAB.parent/'android-native-init-lab-l2store/workspace/private'
M=LAB.parent/'android-native-init-lab/workspace/private'
W=PRIVATE/'diskroot2/slots'
OLD=L/'l2export'
Q=PRIVATE/'tools/qemu-arm64-10.2.1/root/usr'
DEB=M/'outputs/s22plus-resident-m4-apt-h0-20261204/ram/fixture/tree.deb'
LOCK=Path(os.environ['VM7_LOCK'])
require(LOCK.name=='vm7.lock' and LOCK.is_file(),'private lock')
BASE=W/'slots.ext4'


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def backup():
    src,=[p for p in OLD.glob('backup-*/files.tar') if
           digest(p)=='a933edffcc9bef8c5a7b3f5660170474af60988fd93123db610330be5738375c']
    cert=receive.x509.load_pem_x509_certificate((L/'l2armed/keys/server.crt').read_bytes())
    meta=receive.verify_manifest((src.parent/'manifest.signed').read_bytes(),cert,src.parent.name[7:],2)
    receive.verify_archive(src,meta)
    return src


def run(name,kind,disks,delay=None):
    cmd=[Q/'bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76',
         '-smp','2','-m','1024','-nodefaults','-no-reboot','-display','none','-monitor','none',
         '-nic','none','-audio','none','-serial','stdio','-kernel',PRIVATE/'diskroot/Image',
         '-initrd',W/(kind+'.gz')]
    for i,(p,rw) in reversed(list(enumerate(disks))):
        require(p.is_file() and (not rw or p.resolve().parent==W and p.stat().st_nlink==1 and p!=BASE),
                'disposable VM files only')
        block=512 if kind=='install' and i!=1 else 4096
        cmd+=['-drive',f'if=none,id=d{i},format=raw,file={p},cache=writeback,readonly={"off" if rw else "on"}',
              '-device',f'virtio-blk-device,drive=d{i},logical_block_size={block},physical_block_size={block}']
    log=W/(name+'.log')
    trace=[]
    with LOCK.open('rb') as lock, log.open('xb') as out:
        fcntl.flock(lock,fcntl.LOCK_EX)
        start=time.monotonic()
        limit=start+(180 if kind=='install' else 40)
        cut=None
        buf=b''
        with sp.Popen(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT,
                      env=dict(LD_LIBRARY_PATH=str(Q/'lib/x86_64-linux-gnu'),LANG='C')) as proc:
            try:
                with selectors.DefaultSelector() as sel:
                    sel.register(proc.stdout,selectors.EVENT_READ)
                    while True:
                        now=time.monotonic()
                        require(now<limit,'timeout '+name)
                        if cut and now>=cut:
                            proc.kill()
                            break
                        if not sel.select(min(.1,max(0,(cut or limit)-now))):
                            continue
                        chunk=os.read(proc.stdout.fileno(),65536)
                        if not chunk: break
                        out.write(chunk)
                        buf+=chunk
                        while b'\n' in buf:
                            row,buf=buf.split(b'\n',1)
                            event=row.decode(errors='replace').strip()
                            t=time.monotonic()-start
                            trace.append((event,round(t,6)))
                            if delay is not None and event.startswith(delay[0]) and cut is None:
                                cut=start+t+delay[1]
                tail=proc.stdout.read()
                if tail: out.write(tail)
                status=proc.wait(timeout=4)
            finally:
                if proc.poll() is None: proc.kill()
        (W/(name+'.json')).write_text(json.dumps(trace))
    data=log.read_text(errors='replace')
    if delay is None:
        require(status==0,name)
    else:
        require(cut and 'BEGIN_INSTALL' in data and (status==-9 or 'END_INSTALL' in data),name)
    return data,dict(trace)


def prepare():
    src=backup()
    require(digest(DEB)=='5cbe57d830e015571ee86d8b64177978371fca0c5c4ce555ba40c129ee9b87a0','local package')
    for p,expected in [(OLD/'board/archive_filter.h','74435b8c0688ec9eace65adf47997b3e01bde92d7971fa29d47a4ff0bde376a1'),
                       (OLD/'board/tar_worker.inc','3e4b8bad80a143c9f31911c1537844dceb6c80289cf0c754ce4c31d6742c40ee'),
                       (OLD/'vm/plain/virtio_blk.ko','55f277c57fe8852c60e5214bf261e1a735272f4ff09974b8da6ee541425a63fc')]:
        require(digest(p)==expected,'restore dependency')
    sp.run(['aarch64-linux-gnu-gcc','-Wall','-Werror','-O2','-static','-I',OLD/'board',
            HERE/'init.c','-o',W/'init'],check=True)
    sp.run(['file',W/'init'],check=True)
    common={'init':(W/'init').read_bytes(),'disk.ko':(OLD/'vm/plain/virtio_blk.ko').read_bytes()}
    payload=dict(common,install=b'')
    for p in (OLD/'donor/capsule').rglob('*'):
        if p.is_file(): payload['archiver/'+str(p.relative_to(OLD/'donor/capsule'))]=p.read_bytes()
    image(W/'install.gz',payload)
    common.update(service=(HERE/'service.sh').read_bytes(),inittab=b'id:2:initdefault:\nr2:2:once:@/run/service\n')
    for kind,extra in [('change',{'rw':b'','tree.deb':DEB.read_bytes()}),('check',{}),('fallback',{'second':b''}),
                       ('bad',{'bad-slot':b''})]:
        image(W/(kind+'.gz'),dict(common,**extra))
    if not BASE.exists():
        tmp=W/'staging.ext4'
        with tmp.open('xb') as f: f.truncate(2<<30)
        sp.run(['mke2fs','-qF','-t','ext4','-b','4096','-i','65536','-I','256','-m','0','-O',
                '^orphan_file,^metadata_csum_seed,^resize_inode','-E','lazy_itable_init=1,lazy_journal_init=1,nodiscard',tmp],check=True)
        outs=[W/('slot-'+k+'.tar') for k in 'AB']
        for p in outs:
            with p.open('xb') as f: f.truncate(384<<20)
        raw,_=run('restore','install',[(src,False),(tmp,True),*((p,True) for p in outs)])
        require('RELEASED' in raw,'incomplete restore')
        before=manifest(src)
        for i,p in enumerate(outs):
            length=int(re.search(f'EXPORT {i} (\\d+)',raw)[1])
            require(0<length<=384<<20,'empty slot')
            with p.open('r+b') as f:f.truncate(length)
            require(manifest(p)==before,'slot metadata drift')
            print(i,len(before),digest(p))
        model.check_fs(tmp)
        tmp.rename(BASE)
    if (W/'test-bad.json').exists(): return
    for name,kind in [('test-a','check'),('test-b','fallback'),('test-bad','bad')]:
        raw,_=run(name,kind,[(BASE,False)])
        require(('RAM_RESCUE' if kind=='bad' else 'BOOT_RESULT absent clean absent') in raw, name)


def clone(path):
    require(path.parent==W and not path.exists() and not path.is_symlink(),'new fixture')
    sp.run(['cp','--reflink=auto','--sparse=always',BASE,path],check=True)


def test_control():
    path=W/'control.ext4'
    clone(path)
    raw,times=run('control','change',[(path,True)])
    require('BOOT_RESULT installed clean present' in raw,'install failed')
    check(path,'control')
    for kind in ['check','fallback']:
        raw,_=run('control-'+kind,kind,[(path,False)])
        require(('BOOT_RESULT installed clean present' if kind=='check' else
                 'BOOT_RESULT absent clean absent') in raw,'retention')
    print('APT elapsed',times['END_INSTALL']-times['BEGIN_INSTALL'])


def check(path,name):
    with path.open('rb') as f:
        f.seek(1120)
        dirty=bool(f.read(1)[0]&4)
    with (W/(name+'.fsck')).open('xb') as log:
        rc=sp.run(['e2fsck','-p',path],stdout=log,stderr=sp.STDOUT).returncode
        require(rc in (0,1),'preen failed')
        sp.run(['e2fsck','-fn',path],stdout=log,stderr=sp.STDOUT,check=True)
    return dirty,rc


def campaign():
    t=dict(json.loads((W/'control.json').read_text()))
    duration=t['END_INSTALL']-t['BEGIN_INSTALL']
    randomizer=random.Random(20261224)
    rows=[]
    markers=['BEGIN_INSTALL','pmstatus:tree:20.','pmstatus:tree:40.0000:Installing',
             'pmstatus:tree:60.','pmstatus:tree:20.']
    for n in range(90):
        name='cut-%02d'%n
        path=W/(name+'.ext4')
        clone(path)
        m=markers[n%len(markers)]
        first=next(v for k,v in t.items() if k.startswith(m))
        delay=randomizer.uniform(.01,.88)*(t['END_INSTALL']-first)
        raw,events=run(name,'change',[(path,True)],(m,delay))
        dirty,rc=check(path,name)
        result,_=run(name+'-boot','check',[(path,False)])
        match=re.search(r'^BOOT_RESULT (.*)$',result,re.M)
        require('INSTALLED_PID1' in result and match,'boot failed '+name)
        row=dict(case=name,marker=m,delay=delay,dirty=dirty,preen=rc,cut='END_INSTALL' not in raw,
                 phase=next((k[:56] for k in reversed(events) if k.startswith(('pmstatus','Unpacking','Setting up','Preparing','BEGIN_INSTALL'))),'?'),
                 result=match[1])
        with (W/'results.jsonl').open('a') as f:print(json.dumps(row),file=f,flush=True)
        print(row,flush=True)
        rows.append(row)
        if sum(r['cut'] for r in rows)>=50: return
    raise ValueError('insufficient in-transaction cuts')


if __name__=='__main__':
    os.umask(0o077)
    W.mkdir(exist_ok=True,parents=True)
    for step in sys.argv[1:]:
        {'prepare':prepare,'control':test_control,'campaign':campaign}[step]()

"""H0 only. Boot the exact single-member RAM payload plus a VM /init plus disjoint /vm files.
Never attaches a host network, serial line, USB controller or block device.
"""
from pathlib import Path
import argparse
import fcntl
import gzip
import hashlib
import json
import os
import re
import stat
import shlex
import subprocess as sp
import sys
import time

import lab
import clock_vm
import kernel_pin
import original
from original import manifest
import parent_check
import route
from profiles import MODEL
from lab import require

def only(data,old,new):
    require(data.count(old)==1,'expected one '+old)
    return data.replace(old,new)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

HERE=lab.HERE
ROOT=lab.LAB/'server7-image'
FIRST=('legacy','manual')
PAIRED=(*FIRST,'upgrade','trial','final')


def board_path(batch,role):
    name='server7-30' if role in ('old',*FIRST,'upgrade') else MODEL.loader
    return batch/name/'board-final'



def payload(batch,role):
    b=board_path(batch,role)
    blob=(b/'init.cpio.zst').read_bytes() if role not in ('old',*FIRST,'upgrade') else None
    sys.path[:0]=[str(HERE.parents[2]/'scripts/revalidation'),str(HERE.parents[2])]
    from s22plus_autonomous_inspect_v1 import unpack_boot
    image=ROOT/'leased-kernel/Image'
    require(sha(image)==kernel_pin.IMAGE,'kernel identity')
    if role=='trial':
        require(batch.name.startswith('profiles-') and b'rehearsal_only' in (b/'init').read_bytes(),'trial')
        return image,blob,None
    out=ROOT/'withdrawn-96f83aa4' if role=='old' else lab.LAB/'outputs'/MODEL.loader
    if role in (*FIRST,'upgrade'):out=lab.LAB/'outputs/server7-30'
    ap=out/'AP.tar.md5'
    d=json.loads((out/'server7.json').read_bytes())
    digest=sha(ap)
    require(d['ap_sha256']==digest and d['kernel']==kernel_pin.IMAGE and
            (role=='old')==(digest==parent_check.OLD),'AP pin')
    raw=unpack_boot(ap.read_bytes())['kernel']
    if role=='old':
        blob=parent_check.frame(raw,d['ramdisk'])
    if role in (*FIRST,'upgrade'):
        require(digest==original.FIRST_AP,'wrong original')
        blob=original.frame(raw,d['ramdisk'])
    require(raw.count(image.read_bytes())==1 and raw.count(blob)==1 and
            hashlib.sha256(blob).hexdigest()==d['ramdisk'],'embedded kernel and initramfs')
    start=raw.index(blob)
    return image,raw[start:start+len(blob)],digest


def segment(text,a,b):
    i=text.index(a)
    return text[i:text.index(b,i)]


def adapter(work,board,role,creds):
    """Use the board handoff and promotion predicates. Substitute only hardware,
    PCI ownership, model identities and the fixture health sensors."""
    seed=lab.seed_disk(work).parent
    sp.run([sys.executable,'-B',HERE/'storage.py',work,seed,MODEL.loader,'station'],check=True)
    (work/'runtime.inc').write_bytes((HERE/'board_runtime.inc').read_bytes())
    for name in ('handoff.inc','ram_guard.h','return.inc'):
        (work/name).write_bytes((board/name).read_bytes())
    def read(n):return (board/n).read_text()
    diag=read('server4_diag.inc')
    guard=segment(read('board.inc'),'static int read_small','static int network(')
    guard+=read('guardian_prefix.inc')[read('guardian_prefix.inc').index('static int command_from'):]
    guard+='#include "ram_guard.h"\n#include "return.inc"\n'
    guard+=segment(read('board_guard.inc'),'static struct ram_witness sample_life','#include "server_heat.h"')
    guard+='static void s4_end(const char *k,long long val,long long lim,uint64_t t){dprintf(2,"BOOT_CHECK %s value=%lld limit=%lld\\n",k,val,lim);}\n'
    guard+=segment(diag,'static int s4_error','static int s4_reason')
    (work/'sealed_guard.inc').write_text(guard)
    p=work/'storage.inc'
    s=p.read_text()
    s=s.replace('    uint64_t health,','    _Atomic uint64_t health,').replace('    int armed,','    _Atomic int armed,')
    s=s.replace('life->health=life->last_cpu=life->last_ping=life->gauge_end=life->lan=life->usb=ms();','')
    s=only(s,'return life->health;', 'return ms();')
    p.write_text(s)
    p=work/'worker.inc'
    t=only(p.read_text(),'wait_epoch(200)','wait_epoch(30000)')
    if role in ('upgrade','final','trial'):
        t=only(t,'#define S7_RESUME_ONLY 0','#define S7_RESUME_ONLY 1')
    for name in ('l2.gpt','l2.uuid','nonce','g0q_ml030.ko'):
        t=only(t,'"/'+name+'"','"/vm/'+name+'"')
    p.write_text(t)
    p=work/'operate.inc'
    p.write_text(only(p.read_text(),'    if ((rc=vm_permit())) return rc;',''))
    p=work/'runtime.inc'
    # No simulated permits or heat, and no changes to the actual timed end.
    t=p.read_text().replace('#ifdef PAIR_VM','#if 0')
    if role in (*FIRST,'upgrade','trial'):
        t=only(t,'finish=proof.epoch+SLOT_SECONDS*1000ULL','finish=now_ms()+225000')
    p.write_text(t)
    from ipaddress import IPv4Address
    original=(lab.LAB/'diskroot4/server5.l1').read_text()
    pc,gw,lan,_,_=route.addresses(original)
    host=next(x for x in lan.hosts() if x not in (pc,gw))
    vm=clock_vm.fixture(work,gw)
    args=vm['peer-setup'].decode().split('/testpeer ')[1].split()
    args[1]=args[-1] # an isolated public-range address in the veth fixture
    probe=''
    if role in PAIRED:
        pkg,=(lab.inputs(work)/'mirror/pool/main/t/tree').glob('tree_*.deb')
        sample=pkg.read_bytes()
        from slot_packages import STORE
        db=json.loads((STORE/'pool.json').read_bytes())
        require(db['tree'][0].endswith('/'+pkg.name) and sha(pkg)==db['tree'][2],'pinned sample digest')
        (work/'sample.deb').write_bytes(sample)
        expected=400 if role in FIRST else 644
        probe=' && /bin/bash -c '+shlex.quote(f'expected={expected}\nmanual={int(role=="manual")}\ndigest={sha(pkg)}\n'+(HERE/'mode_probe.sh').read_text())
    usb=json.loads((board.parent/'delivery.json').read_bytes())['network']['device_ip']
    busy='/network/busybox ip '
    def commands(lines):return 'set -e; '+'; '.join(busy+x for x in lines)
    constants=dict(VM_NTP=vm['debian/testpeer'].decode(),VM_PC=(HERE/'boot_peer.py').read_text(),
        VM_KEY=creds.hex(),VM_RENEW=str(MODEL.renew_seconds),DISK_NAME=str(host),
        VM_RAM_LINKS=commands(['link set lo up',f'addr add {IPv4Address(usb)}/32 dev lo',
                               f'route replace default via {gw} dev wlan0']),
        VM_PEER_LINKS=commands(['link set lo up']+[f'addr add {ip}/32 dev lo' for ip in args[2:]]))
    constants['VM_LOGIN']=probe
    if role in PAIRED:
        constants['VM_NTP']=(HERE/'mirror_peer.py').read_text()+'\n'+constants['VM_NTP']
    compile(constants['VM_NTP'],'peer','exec')
    sp.run(['bash','-n'],input=(HERE/'mode_probe.sh').read_text(),text=True,check=True)
    source=''.join(f'#define {key} {json.dumps(v)}\n' for key,v in constants.items())
    source+='#define VM_NTP_ARGS '+','.join(json.dumps(a) for a in args)+'\n'
    source+=f'#define HOME_IP {int(host)}U\n#define MIRROR_IP {int(pc)}U\n#define GW_IP {int(gw)}U\n'
    source+=f'#define SHORT_BOOT {int(role in (*FIRST,"upgrade","trial"))}\n'
    (work/'sealed_inputs.h').write_text(source)
    (work/'model.h').write_text('')
    wire=(lab.DISK/'slots/lan_vm.inc').read_text()
    (work/'links.inc').write_text('static int peer_ns;\n'+segment(wire,'static struct rtattr','static void vm_lan'))
    code=(HERE/'supervisor.c').read_text()
    # The host-side adapter has no container launcher. /s7/manager comes from the AP.
    code=code[:code.index('static void dns(')]+'#endif\n#include "sealed_init.inc"\n'
    exe=work/'hardware'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s','-I',work,'-I',HERE,
            '-DPAIR_VM','-DNONCE_WRITER','-DSERVER7','-DSTATION_VM','-Wno-unused-function',
            '-Wno-unused-variable','-I',HERE.parents[2]/'native-init',
            '-I',HERE.parents[2]/'mainline/s22plus_soak_h0','-x','c','-','-o',exe],input=code,text=True,check=True)
    sp.run(['file',exe],check=True)
    return exe.read_bytes()


def initrd(work,batch,role):
    image,blob,digest=payload(batch,role)
    key=os.urandom(32)
    if role in PAIRED:
        private=work/'model.secret'
        if not private.exists() and role in FIRST:
            with private.open('xb') as stream:stream.write(key)
        key=private.read_bytes()
        require(len(key)==32 and private.stat().st_mode&0o077==0,'isolated model binding')
    init=adapter(work,board_path(batch,role),role,key)
    media=work/'media'
    files=work/'files'
    seed=lab.seed_disk(work).parent
    extra={'init':init,'g0q_ml030.ko':(ROOT/'modules/pci.ko').read_bytes(),
           'l2.gpt':(media/'pair').read_bytes(),'l2.uuid':(media/'uuid').read_bytes(),
           'nonce':(seed/'nonce').read_bytes(),'enroll':key,'client':(files/'client').read_bytes(),
           'public':(files/'client.pub').read_bytes(),'host':(files/'host').read_bytes(),
           'known':b'lab '+(files/'host.pub').read_bytes()}
    if role in PAIRED:extra['sample.deb']=(work/'sample.deb').read_bytes()
    rows=[('vm',stat.S_IFDIR|0o700,b'',0,0)]
    rows.extend(('init' if k=='init' else 'vm/'+k,stat.S_IFREG|(0o500 if k=='init' else 0o400),v,0,0) for k,v in extra.items())
    overlay=gzip.decompress(lab.model.vm.archive(rows))
    archive=blob+b'\0'*(-len(blob)%4)+overlay
    dst=work/'sealed.initrd'
    dst.write_bytes(archive)
    back=dst.read_bytes()
    require(back[:len(blob)]==blob,'original sealed bytes')
    before=manifest(sp.check_output(['zstd','-dc'],input=blob))
    added=manifest(back[len(blob)+(-len(blob)%4):])
    require(set(before)&set(added)=={'init'} and not any(n.split('/')[0]=='vm' for n in before),'VM overlap')
    require(set(added)=={r[0] for r in rows},'VM contents')
    if role=='final':
        require(b'resume_missing' in (board_path(batch,role)/'init').read_bytes(),'resume only')
        original.compare(before)
    effective=before|added
    changed=[k for k in before if effective[k]!=before[k]]
    require(changed==['init'],'replacement list')
    print('Unmodified members',len(before)-1,'VM replacements',changed,
          'additional entries',sorted(set(added)-set(before)),flush=True)
    receipt=dict(ap=digest,role=role,ramdisk=hashlib.sha256(blob).hexdigest(),kernel=sha(image),
                 unchanged=len(before)-1,changed=changed,overlay=added,initrd=sha(dst),adapter=sha(work/'hardware'))
    return image,dst,key,receipt


def check(work,role,log,key):
    raw=log.read_bytes().replace(b'\r',b'')
    if role=='old':
        require(b'Permission denied (publickey' in raw and b'RAM stop debian-failed' in raw and
                b'BOOT_END clean=0 promoted=0 stopped=1' in raw and b'BOOT_PERMIT' not in raw and
                b'BOOT_PROBE ok' not in raw and b'slot-start' not in raw,'expected old self-key refusal')
        return dict(probe=False,promoted=False)
    import slot_read
    require(b'VM_DNS_NTP' in raw and b'BOOT_TIME utc=1' in raw,'RAM DNS and trusted UTC')
    stamps=[b'BOOT_RAM pid1',b'RAM systemd ready',b'BOOT_PROBE ok',b'BOOT_PROMOTED epoch=',
            b'BOOT_FORCED_UID',f'BOOT_PERMIT {MODEL.blocks} {MODEL.flushes}'.encode(),b'NOTE slot-start=1',
            b'NOTE lease-ms=',b'BOOT_LOGIN',b'storage_4k used=',b'BOOT_INNER systemd ssh sudo budget',
            b'BOOT_RELEASE st=0 state=2',b'last_stop=timer',b'BOOT_END clean=1 promoted=1 stopped=0']
    i=0
    for value in stamps:
        j=raw.find(value,i)
        require(j>=0,'missing or out of order '+value.decode())
        i=j+len(value)
    require(b'RAM stop' not in raw and b'REFUSE' not in raw and b'BOOT_CHECK' not in raw,'boot refusal')
    seed=lab.seed_disk(work).parent
    facts=json.loads((seed/'fixture.json').read_bytes())
    facts['map_sha256']=(seed/'map').read_text()
    boot,=re.findall(rb'^VM id=(.*)$',raw,re.M)
    row=slot_read.record(raw.decode(errors='replace'),key,boot.decode(),facts,(seed/'nonce').read_bytes(),MODEL.loader)
    require(not row['errno'] and row['begin_ms']>=30000,'storage proof')
    elapsed,=re.findall(rb'BOOT_END .*elapsed=(\d+)',raw)
    budget=re.findall(rb'storage_4k used=(\d+) remaining=(\d+) flushes_used=(\d+) flushes_remaining=(\d+)',raw)
    require(len(budget)>=2 and all(int(a)+int(b)==MODEL.blocks and int(c)+int(d)==MODEL.flushes
                                   for a,b,c,d in budget),'budget display')
    require(int(budget[-1][0])==row['blocks'] and int(budget[-1][2])==row['flushes'],'final ledger')
    if role=='final':
        require(1800000<=int(elapsed)<1820000 and row['elapsed_ms']>=1600000,'full stay')
    if role in PAIRED:
        ok=int(role not in FIRST)
        for user in ('_apt','lab'):
            require(f'MODE_PROBE user={user} dns={ok} download={ok}'.encode() in raw,user+' download')
        require(b'falling back to frontend' not in raw and b'capitalize the first' not in raw,'debconf warning')
        require(b'PERSISTED_HOME_AND_TREE' in raw and raw.count(b'MODEL_DOWNLOAD')>=2*ok,'persistent login')
        if role=='manual':
            require(b'MANUAL_MODES_644' in raw,'operator chmod')
        if role not in FIRST:
            require(b'KST_AND_DEBCONF_OK' in raw,'guest time and debconf')
            for label in (b'resolver_mode',b'pins_mode'):
                require(raw.count(b'NOTE '+label+b'=420')==int(role!='final'),'selective mode update')
            for label in (b'localtime',b'apt',b'apt-get'):
                require(raw.count(b'NOTE '+label+b'=1')==1,'defaults applied')
    return dict(probe=True,promoted=True,seconds=int(elapsed)/1000,
                permits=raw.count(b'BOOT_PERMIT'),blocks=row['blocks'],flushes=row['flushes'])


def run(work,batch,role):
    lab.init()
    require(work.resolve()==work and work.parent==lab.WORK and work.name.startswith('run-') and
            batch.parent==ROOT and batch.resolve()==batch,'private fixtures')
    kernel,archive,key,receipt=initrd(work,batch,role)
    disk=work/'sealed.raw'
    seed=lab.seed_disk(work)
    q=lab.model.vm.retained_qemu()
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','4',
          '-m',str(MODEL.ram_mib),'-nodefaults','-no-reboot','-display','none','-serial','stdio',
          '-monitor','none','-nic','none','-device','virtio-rng-pci','-audio','none','-kernel',kernel,
          '-initrd',archive,'-device','ufs,id=testufs,mcq=off','-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback',
          '-device','ufs-lu,drive=d0,lun=0']
    log=work/(role+'-'+str(time.time_ns())+'.log')
    print(log,flush=True)
    with Path(os.environ['VM7_LOCK']).open() as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        require(not disk.exists() and not disk.is_symlink(),'no previous disk')
        source=work/'legacy.raw' if role in ('trial','upgrade') else work/'manual.raw' if role=='final' else seed
        if source!=seed:
            require(source.is_file() and source.resolve()==source and source.stat().st_nlink==1,'legacy model')
        lab.model.clone(source,disk)
        try:
            env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=os.environ['TMPDIR'])
            with log.open('xb',buffering=0) as fp:
                sp.run(args,cwd=work,env=env,timeout={'old':130,'final':2500}.get(role,470),
                       stdin=sp.DEVNULL,stdout=fp,stderr=sp.STDOUT,check=True)
            lab.model.compare(seed,disk,False)
            if role=='old':
                import refusals
                require(refusals.digest(lab.model,seed)==refusals.digest(lab.model,disk),'withdrawn wrote')
            result=check(work,role,log,key)
            receipt.update(result=result,log=log.name,sha256=sha(log))
            (work/(role+'.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
            if role in FIRST:
                require(not (work/(role+'.raw')).exists(),'do not replace a previous model')
                disk.rename(work/(role+'.raw'))
            print(role,result,'PASS')
        finally:
            disk.unlink(missing_ok=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role',choices=('old',*PAIRED))
    parser.add_argument('work',type=Path)
    parser.add_argument('batch',type=Path)
    args=parser.parse_args()
    run(args.work,args.batch,args.role)

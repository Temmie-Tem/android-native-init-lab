"""Offline ARM64 systemd prototype. Uses only sparse disposable UFS files."""
import argparse
import fcntl
import gzip
import lzma
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import time

import bridge
import refusals
import proof


HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/'private'
WORK=LAB/'home-server'
DISK=HERE.parent/'diskroot'
sys.path[:0]=[str(DISK),str(HERE.parents[2])]
from virtual import model, require, WORK as BOOT
from slot_packages import index,sha,STORE,POOL
from profiles import MODEL
from server6_vm import vm_lock
import route, slot_lan

def init():
    os.umask(0o077)
    if sys.argv[1:2] in (['heat-apt'],['heat-idle']):
        require(os.nice(0)==0,f'check=priority measured={os.nice(0)} limit=0')
    elif os.nice(0)<12:os.nice(12-os.nice(0))
    (WORK/'tmp').mkdir(parents=True,exist_ok=True)
    (LAB/'server7-image/tmp').mkdir(parents=True,exist_ok=True)
    for key in ('TMPDIR','TMP','TEMP'):os.environ[key]=str(WORK/'tmp')
    tempfile.tempdir=str(WORK/'tmp')
    from scripts.lab.build_inputs import prepare
    prepare('server7-30')
    vm_lock()
    require(WORK.resolve()==WORK and MODEL.ram_mib<=1536,f'check=vm_memory measured={MODEL.ram_mib} limit=1536')


def inputs(work):
    # Private, offline repository. The mirror holds no new signing key.
    db=json.loads((STORE/'pool.json').read_text())
    output=work/'files'
    packages=index()
    # Check the local lookup table itself against Debian's signed index.
    catalog={}
    for entry in lzma.decompress(packages).split(b'\n\n'):
        fields=dict(line.split(b': ',1) for line in entry.splitlines()
                    if line.startswith((b'Package: ',b'Filename: ',b'SHA256: ')))
        if fields.get(b'Package',b'').decode() in db:
            catalog[fields[b'Package'].decode()]=(fields[b'Filename'].decode(),fields[b'SHA256'].decode())
    def deb(name):
        dest,_,digest=db[name]
        src=LAB/'build-inputs/l2/packages'/(name+'.deb')
        blob=Path(src).read_bytes()
        require(catalog[name]==(dest,digest) and sha(blob)==digest and dest.startswith('pool/main/') and '..' not in dest,'archive '+name)
        return Path(src)

    if not (output/'ready').exists():
        output.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as build:
            folder=Path(build)
            bridge.build(folder,LAB)
            for mod in ('llc/llc.ko','802/stp.ko','bridge/bridge.ko'):
                shutil.copyfile(folder/mod,output/Path(mod).name)
        base=output/'mirror/dists/trixie/main/binary-arm64'
        (base/'by-hash/SHA256').mkdir(parents=True,exist_ok=True)
        (base/'Packages.xz').write_bytes(packages)
        (base/'by-hash/SHA256'/sha(packages)).write_bytes(packages)
        shutil.copyfile(POOL/'InRelease',base.parents[1]/'InRelease')
        for name in ('tree','cron','dbus-daemon','dbus-bin','dbus-session-bus-common','libexpat1','libdbus-1-3'):
            p=output/'mirror'/db[name][0]
            p.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(deb(name),p)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for name in ('busybox-static','openssh-client','libc6','libssl3t64','libselinux1','libpcre2-8-0',
                         'libgssapi-krb5-2','libkrb5-3','libk5crypto3','libkrb5support0','libkeyutils1',
                         'libcom-err2','libzstd1','libedit2','libtinfo6','libbsd0','libmd0','zlib1g','libcrypt1'):
                sp.run(['dpkg-deb','-x',deb(name),tmp],check=True)
            root=Path(tmp)/'usr'
            shutil.copyfile(root/'bin/busybox',output/'busybox')
            shutil.copyfile(root/'bin/ssh',output/'ssh')
            for f in (root/'lib/aarch64-linux-gnu').glob('*.so*'):
                if f.is_file():shutil.copyfile(f,output/f.name)
        for name in ('host','client'):
            if not (output/name).exists():
                sp.run(['ssh-keygen','-q','-t','ed25519','-C','','-N','','-f',output/name],check=True)
        (output/'ready').touch()
    return output


def archive(work,mode,seed,heat=None,publication=None,*,continuation=False):
    out=inputs(work)
    # All endpoints are in this VM. No host interface or outside resolver.
    original=(LAB/'diskroot4/server5.l1').read_text()
    upstream,router,lan,peer,guest=route.addresses(original)
    host=next(x for x in lan.hosts() if x not in (upstream,router))
    from ipaddress import IPv4Address
    import hashlib
    public=next(ip for ip in (IPv4Address(hashlib.sha256(('mirror'+str(i)).encode()).digest()[:4])
                         for i in range(100)) if ip.is_global and not ip.is_multicast)
    (work/'model.h').write_text(''.join(f'#define {k.upper()} {v}\n' for k,v in vars(MODEL).items() if isinstance(v,int))+
        f'#define RAM_IP {int(peer)}U\n#define DISK_IP {int(guest)}U\n#define DISK_NAME "{host}"\n'
        f'#define PUBLIC_IP {int(public)}U\n#define PUBLIC_NAME "{public}"\n#define PEER_NAME "{upstream}"\n'
        f'#define HOME_IP {int(host)}U\n#define MIRROR_IP {int(upstream)}U\n#define DISK_ROUTER "{peer}"\n')
    wire=(DISK/'slots/lan_vm.inc').read_text()
    (work/'links.inc').write_text('static int peer_ns;\n'+wire[wire.index('static struct rtattr'):wire.index('static void vm_lan')])
    sp.run([sys.executable,"-B",HERE/"storage.py",work,seed,'server7-cut' if mode in ('cut','spent') else MODEL.loader,mode],check=True)
    if continuation:
        require(mode=='cut' and not publication and not heat,'isolated VM recovery only')
        import continuation as experiment
        experiment.inject(work)
    if publication:
        from publication import instrument
        instrument(work,publication=='old')
    exe=work/'supervisor'
    modules=LAB/"server7-image"/'modules'
    if not (modules/'pci.ko').exists():sp.run([sys.executable,"-B",HERE/"gate.py"],check=True)
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s','-I',work,'-DPAIR_VM','-DNONCE_WRITER','-DSERVER7',
            '-Wno-unused-function','-I',HERE.parents[2]/'native-init',HERE/'supervisor.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    rootcheck=work/'root-check'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s',HERE/'root_check.c','-o',rootcheck],check=True)
    sp.run(['file',rootcheck],check=True)
    pressure=work/'pressure'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s','-I',work,HERE/'pressure.c','-o',pressure],check=True)
    sp.run(['file',pressure],check=True)
    guard=(DISK/'slots/inside.sh').read_text()
    policy='#!/bin/bash\nset -euo pipefail\n'+guard[guard.index('fail()'):guard.index('audit()')]
    policy+=guard[guard.index('allowed()'):guard.index('protected()')]
    policy+=guard[guard.index('    while IFS= read -r deb'):guard.index('    exit 0 ;;')]
    sp.run(['bash','-n'],input=policy,text=True,check=True)
    blobs={'config/package-policy':policy.encode(),'config/pressure':pressure.read_bytes(),'mode':mode.encode(),'init':exe.read_bytes(),'bin/sh':b'busybox','bin/busybox':(out/'busybox').read_bytes(),
           'ssh':(out/'ssh').read_bytes(),'client':(out/'client').read_bytes(),
           'known':b'lab '+(out/'host.pub').read_bytes(),'etc/passwd':b'root:x:0:0:root:/:/bin/sh\n',
           'etc/group':b'root:x:0:\n','etc/nsswitch.conf':b'passwd: files\ngroup: files\nhosts: files\n',
           'config/host':(out/'host').read_bytes(),'config/lab.pub':(out/'client.pub').read_bytes(),
           'config/resolv.conf':f'nameserver {upstream}\n'.encode(),
           'config/sshd_config':(HERE/'sshd_config').read_bytes(),
           'prepare':(HERE/'prepare.sh').read_bytes(),'config/check':(HERE/'inside.sh').read_bytes()}
    blobs['operator.seed']=(out/'client.pub').read_bytes()
    blobs['config/root-check']=rootcheck.read_bytes()
    for name, data in slot_lan.network(work).items():
        if name=='l1.nft':blobs[name]=route.rules(original,fixture=True)
        elif name=='veth.ko':continue
        else:blobs[name]=data
    for name in route.NAT:blobs[name+'.ko']=(modules/(name+'.ko')).read_bytes()
    blobs['config/router']=str(peer).encode()
    media=work/'media'
    # The model GPT may repeat, its ext4 UUID does not. Never substitute
    # files from a different trial if the per-workdir pins are missing.
    require(all((media/name).is_file() for name in ('pair','uuid')),
            'check=VM_identity measured=missing limit=matching_seed')
    blobs.update({'g0q_ml030.ko':(modules/'pci.ko').read_bytes(),
                  'inventory':(LAB/'diskroot4/inventory').read_bytes(),
                  'l2.gpt':(media/'pair').read_bytes(),'l2.uuid':(media/'uuid').read_bytes(),
                  'nonce':(seed/'nonce').read_bytes(),'slot.key':bytes(32)})
    for name,f,h in [('sd_mod.ko',BOOT/'sd/sd_mod.ko','0b1b1d7015f82bdffb67df7bfb88346756df70af816d13cc8559a87122d9289a'),
                     ('veth',LAB/'diskroot6/veth/veth.ko','68cd0310a739494b846ee1daaa949b7bb9a961b9b5ca67821a8d4839245fd95b')]:
        blobs[name]=f.read_bytes()
        require(sha(blobs[name])==h,'module '+name)
    for name in ('llc/llc.ko','802/stp.ko','bridge/bridge.ko'):
        blobs[Path(name).stem]=(out/Path(name).name).read_bytes()
    for file in out.glob('*.so*'):
        blobs[('lib/' if file.name.startswith('ld-') else 'lib/aarch64-linux-gnu/')+file.name]=file.read_bytes()
    for file in (out/'mirror').rglob('*'):
        if file.is_file():blobs[str(file.relative_to(out))]=file.read_bytes()
    if mode=='cut':
        sp.run([sys.executable,'-B',HERE/'gate.py','watchdog'],check=True)
        blobs['test-watchdog']=(modules.parent/'watchdog.ko').read_bytes()
    if continuation:
        blobs['lab-secret']=os.urandom(32)
        blobs['lab-binding']=hashlib.sha256(os.urandom(32)+b''.join(
            hashlib.sha256(blobs[k]).digest() for k in sorted(blobs))).digest()
    archive_modes={}
    if mode=='station':
        import station_fixture
        fixture,archive_modes=station_fixture.fixture(work,LAB,out)
        blobs.update(fixture)
        if not publication:
            blobs['s7/configure']+=b'/network/busybox cp /config/root-check usr/local/sbin/root-check\n/network/busybox chmod 0555 usr/local/sbin/root-check\n'
            blobs['s7/start']=blobs['s7/start'].replace(b'test -r /run/server7/allow',b'test -r /run/server7/allow\n/usr/local/sbin/root-check station')
            import clock_vm
            blobs.update(clock_vm.fixture(work,router))
        if publication:
            from publication import SENTINEL
            blobs['publication']=SENTINEL
            if publication=='old':
                blobs['s7/configure']=blobs['s7/configure'].replace(b'test -f usr/lib/systemd/systemd',b'cd /run/l2/.diskroot/.C.staging')
        if heat=='prior-root':
            sp.run([sys.executable,'-B',HERE/'parent_check.py',work],check=True)
            blobs['s7/manager']=(work/'prior-manager').read_bytes()
        if heat:blobs[heat]=b'1'
        if heat in ('heat-apt','withdraw-apt'):
            # A one-package tree install can reach configuration between
            # samples. Keep the proof strict and exercise an actual batch.
            line=b'apt-get --no-install-recommends -y install tree'
            require(blobs['s7/start'].count(line)==1,'fixture install')
            blobs['s7/start']=blobs['s7/start'].replace(line,line+b' dbus-daemon')
        # Apt escapes the tilde in libexpat1. The test TLS server uses
        # literal file names. Alias the identical authenticated bytes.
        for k,data in list(blobs.items()):
            if k.startswith('mirror/pool/') and '~' in k:
                alias=k.replace('~','%7e')
                require(alias not in blobs,'ambiguous encoded fixture')
                blobs[alias]=data
        # s_server -HTTP serves a complete message. Delimit binary objects
        # explicitly. APT must not have to guess EOF on a persistent TLS link.
        for k, data in blobs.items():
            if k.startswith("mirror/"):
                header=f"HTTP/1.1 200 OK\r\nContent-Length: {len(data)}\r\nConnection: close\r\n\r\n"
                blobs[k]=header.encode()+data
    dirs={'dev','proc','sys','tmp','run','disk','realm','root','bin','etc','config'}
    for k in blobs:dirs.update(str(p) for p in Path(k).parents if p!=Path('.'))
    dirs.update(('debian','debian/slot'))
    files=[(k,stat.S_IFDIR|0o755,b'',0,0) for k in sorted(dirs)]
    files.append(('dev/console',stat.S_IFCHR|0o600,b'',5,1))
    for k,data in blobs.items():
        perm=0o120777 if k=='bin/sh' else 0o100555 if k.startswith('lib/ld-') or k in ('init','s7/manager','network/busybox','openssl','bin/busybox','ssh','l1-filter','prepare','config/check','config/pressure','config/root-check','config/package-policy') else 0o100400 if k in ('client','config/host') else 0o100444
        if k=='debian/usr/bin/python3' or k.endswith('/ld-linux-aarch64.so.1'):
            perm=0o100555
        if mode=='station' and k.startswith('s7/'):
            require(k in archive_modes,'no phone mode for '+k)
        files.append((k,archive_modes.get(k,perm),data,0,0))
    if 'time-test' in blobs:
        files.extend([('debian/lib',0o120777,b'usr/lib',0,0),
                      ('debian/usr/lib/ld-linux-aarch64.so.1',0o120777,b'aarch64-linux-gnu/ld-linux-aarch64.so.1',0,0)])
    if mode=='station':
        import original as first_archive
        first_archive.match(files)
    # The initrd is used uncompressed. Avoid compressing 100 MiB only to
    # decompress it immediately. Keep the existing CPIO writer unchanged.
    from unittest.mock import patch
    with patch.object(model.vm.gzip,'compress',lambda data,mtime:data):
        (work/'boot.cpio').write_bytes(model.vm.archive(files))
    if continuation:return blobs['lab-secret'],blobs['lab-binding']


def seed_disk(work):
    """Use only the private model, never a device node or a live slot."""
    import slot_read
    seed_file=work/'seed'
    if not seed_file.exists():
        import slot_vm
        sys.path.insert(0,str(DISK/'slots'))
        import media
        media.LAB=slot_vm.LAB=work/'media'
        media.prepare()
        seed=slot_vm.trial('s3','install')
        seed_file.write_text(str(seed))
    seed=Path(seed_file.read_text().strip())
    require(seed.parent==LAB/'diskroot4' and seed.name.startswith('s3-vm-'),'model seed')
    raw=(seed/'job.log').read_text(errors='replace')
    result=slot_read.record(raw,bytes(32),re.search(r'VM id=(.*)',raw)[1].strip(),
            json.loads((seed/'fixture.json').read_text()),(seed/'nonce').read_bytes(),'s3',vm=True)
    require(not result['errno'] and result['post']==(seed/'map').read_text(),'installed model')
    raw_file=seed/'job.raw'
    require(raw_file.resolve()==raw_file and raw_file.is_file() and raw_file.stat().st_size==model.SIZE,'disposable source')
    return raw_file


def audit_recovery(seed, disk):
    """Host-only, after VM exit. No fsck or debugfs in the supervisor."""
    def read(path):
        return sp.check_output(["debugfs", "-R", "cat " + path, image],
                               stderr=sp.DEVNULL)

    with tempfile.TemporaryDirectory(dir=WORK/"tmp") as tmp:
        image = Path(tmp)/"slot.ext4"
        for source in (seed, disk):
            with image.open("xb") as f:
                f.truncate(model.END - model.FIRST)
            model.extent_copy(source, image, model.FIRST, model.END, 0)
            model.check_fs(image)
            other = read("/.diskroot/B/var/lib/dpkg/status")
            if source == seed:
                proof.check("seed_status_present", bool(other), True)
                retained = other
                source_a = read("/.diskroot/A/var/lib/dpkg/status")
            else:
                proof.check("A_status_unchanged", read("/.diskroot/A/var/lib/dpkg/status") == source_a, True)
                proof.check("B_status_unchanged", other == retained, True)
                proof.check("saved_home", read("/.diskroot/server7.live/C/home/lab/saved") == b"persistent\n", True)
                status = read("/.diskroot/server7.live/C/var/lib/dpkg/status")
                installed = set()
                for stanza in status.split(b"\n\n"):
                    fields = dict(line.split(b": ",1) for line in stanza.splitlines()
                                  if line.startswith((b"Package: ", b"Status: ")))
                    if fields.get(b"Status") == b"install ok installed":
                        installed.add(fields[b"Package"])
                for name in ("tree", "dbus-daemon"):
                    proof.check(name + "_installed", name.encode() in installed, True)
            image.unlink()
    return dict(read_only_fsck=True, saved_home=True, packages_on_disk=True, a_status_unchanged=True, b_status_unchanged=True)


LEASE_CASES=('withdraw-before','withdraw-idle','withdraw-apt','silent')


def run(work,mode):
    # Additional full service trial after a real VM interruption. The
    # matrix itself stops just after authenticated operator activation.
    interrupted=mode=='restart-publication'
    if interrupted:
        from publication import execute
        seed=seed_disk(work)
        archive(work,'station',seed.parent,publication='new')
        kernel=Path(sp.check_output([sys.executable,'-B',HERE/'timing.py','kernel'],text=True).strip())
        labdisk=work/'ufs.raw'
        require(not labdisk.exists(),'fresh model required')
        model.clone(seed,labdisk)
        execute(work,kernel,'interrupted',labdisk,'selector_parent')
        mode='station'
    repair=mode if mode in ('repair','repair-error') else None
    if repair:mode='station'
    revoke=mode if mode in (*LEASE_CASES,'prior-root') else None
    if revoke:mode='station'
    heat=mode if mode in ('heat-apt','heat-idle') else None
    if heat:mode='station'
    resume=mode=='resume'
    if resume:
        require((work/'station.json').is_file(),'missing first boot')
        mode='station'
    negative=mode in refusals.CASES
    require(negative or mode in ('test','smoke','offline','station','init','cut','recover'),'mode')
    disk=work/('permit.raw' if revoke else 'repair.raw' if repair else 'heat.raw' if heat else 'negative.raw' if negative else 'ufs.raw')
    seed=seed_disk(work)
    archive(work,mode,seed.parent,repair or heat or revoke or ('with-renew' if interrupted else None))
    if not interrupted and not resume and mode not in ('cut','recover'):
        if disk.exists():
            require(disk.is_file() and disk.resolve()==disk and disk.stat().st_nlink==1,'old model')
            disk.unlink()
        source=work/'ufs.raw' if repair or (negative and mode not in ('altered','rescue','absent')) else seed
        require(source.resolve()==source and source.is_file() and source.stat().st_size==model.SIZE,'disposable model')
        model.clone(source,disk)
        if repair:
            import inspect_vm
            inspect_vm.image(work,disk,fault=repair)
        if negative:
            refusals.mutate(model,mode,disk)
            before=refusals.digest(model,disk)
    require(disk.is_file() and disk.stat().st_nlink==1 and disk.resolve()==disk,'regular image')
    q=model.vm.retained_qemu()
    kernel=Path(sp.check_output([sys.executable,'-B',HERE/'timing.py','kernel'],text=True).strip())
    digest=sha(kernel.read_bytes())
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2',
          '-m',str(MODEL.ram_mib),'-nodefaults','-no-reboot','-display','none','-serial','stdio','-monitor','none',
          '-nic','none','-device','virtio-rng-pci','-audio','none','-kernel',kernel,'-initrd',work/'boot.cpio',
          '-append',f'console=ttyAMA0 rdinit=/init panic=1 loglevel=5 lab={mode}',
          '-device','ufs,id=testufs,mcq=off','-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback',
          '-device','ufs-lu,drive=d0,lun=0']
    result=repair or heat or revoke or ('resume' if resume else mode)
    path=work/(result+'-'+str(time.time_ns())+'.log')
    if mode=='cut':
        args[args.index('-serial')+1]='file:'+path.name
        args+=['-device','i6300esb','-action','watchdog=reset','-qmp','stdio']
    print(path,flush=True)
    cut=mode=='cut'
    with Path(os.environ['VM7_LOCK']).open() as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=os.environ['TMPDIR'])
        if cut:
            # Keep QMP and the guest console separate. A killed hypervisor
            # or the mere presence of a guest log line is never a watchdog.
            proc=sp.run(args,cwd=work,env=env,timeout=1000,capture_output=True,
                        input=b'{"execute":"qmp_capabilities"}\r\n')
            (work/'watchdog.jsonl').write_bytes(proc.stdout)
            (work/'qemu.log').write_bytes(proc.stderr)
            events=[json.loads(line) for line in proc.stdout.splitlines()]
            actions=[e['data']['action'] for e in events if e.get('event')=='WATCHDOG']
            proof.check('watchdog',actions,['reset'])
            proof.check('power_end',[e['data']['reason'] for e in events
                        if e.get('event')=='SHUTDOWN'],['guest-reset'])
        else:
            with path.open('xb',buffering=0) as log:
                proc=sp.run(args,cwd=work,env=env,timeout=200 if heat else 1000,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT)
        rc=proc.returncode
    text=path.read_bytes()
    model.compare(seed,disk,False)
    proof.check('interrupted',cut,mode=='cut')
    proof.check('qemu_exit',rc,0)
    if negative:
        proof.check('read_only',refusals.digest(model,disk)==before,True)
        facts=refusals.verify(mode,text)
        disk.unlink()
    elif revoke:
        if revoke=='prior-root':proof.old_parent(text)
        else:proof.revocation(text,revoke)
        facts=dict(mode=revoke)
        disk.unlink()
    elif repair:
        proof.repair(text,repair)
        facts=dict(mode=repair,replayed=True,ssh=True)
    elif heat:
        facts=proof.heat(text,MODEL,heat)
        facts['nice']=os.nice(0)
    elif mode=='station':
        counters=proof.station(text,MODEL,resume=resume)
        if interrupted:
            for mark in (b'VM STEP verified-A',b'SERVER7_READY'):
                proof.check(mark.decode(),mark in text,True)
        facts=dict(mode=result, manager=True, https=not resume, ssh=True, sudo="lab to UID 0",tls_negative=not resume, **counters)
    else:
        facts=proof.verify(mode,text,MODEL)
    if cut:facts['watchdog']='reset'
    facts['boot_sha256']=sha((work/'boot.cpio').read_bytes())
    facts['outside_extent_unchanged']=True
    if mode=='recover':
        facts['audit']=audit_recovery(seed,disk)
    facts['kernel_sha256']=digest
    facts['console_sha256']=sha(text)
    (work/(result+'.json')).write_text(json.dumps(facts,sort_keys=True,indent=2)+'\n')
    print(result,'PASS',flush=True)


def main():
    init()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=[*refusals.CASES,*LEASE_CASES,'prior-root','restart-publication','repair','repair-error','heat-apt','heat-idle','negative','prepare','init','test','station','resume','offline','cut','recover','smoke','check'])
    p.add_argument('work',nargs='?',type=Path)
    args=p.parse_args()
    work=args.work or Path(tempfile.mkdtemp(prefix='run-',dir=WORK))
    require(work.parent==WORK and work.resolve()==work and work.name.startswith('run-'),'private run')
    print(work,flush=True)
    if args.action=='check':
        for phase in ('test','init','cut','recover',*refusals.CASES,'offline','station','resume'):
            run(work,phase)
    elif args.action=='negative':
        for phase in refusals.CASES:run(work,phase)
    elif args.action=='prepare':inputs(work)
    else:run(work,args.action)


if __name__=='__main__':main()

"""Offline ARM64 systemd prototype. Uses only sparse disposable UFS files."""
import argparse
import fcntl
import gzip
import lzma
from ipaddress import IPv4Network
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
import proof

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[4]/'private'
WORK=LAB/'home-server'
DISK=HERE.parent/'diskroot'
sys.path.insert(0,str(DISK))
from virtual import model, require, WORK as BOOT
from slot_packages import index,sha,STORE,POOL
from profiles import MODEL
from server6_vm import vm_lock

def init():
    os.umask(0o077)
    if os.nice(0)<12:os.nice(12-os.nice(0))
    (WORK/'tmp').mkdir(parents=True,exist_ok=True)
    for key in ('TMPDIR','TMP','TEMP'):os.environ[key]=str(WORK/'tmp')
    tempfile.tempdir=str(WORK/'tmp')
    vm_lock()
    require(WORK.resolve()==WORK and MODEL.ram_mib<=2048,f'check=vm_memory measured={MODEL.ram_mib} limit=2048')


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
        dest,src,digest=db[name]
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


def archive(work,mode):
    out=inputs(work)
    # Random isolated VM-only subnet. No host interface, tap or outside resolution.
    subnet=work/'subnet'
    if not subnet.exists():subnet.write_bytes(os.urandom(2))
    net=IPv4Network(((10<<24)|(int.from_bytes(subnet.read_bytes(),'big')<<8),24))
    peer,guest=net[1],net[2]
    (work/'model.h').write_text(''.join(f'#define {k.upper()} {v}\n' for k,v in vars(MODEL).items() if isinstance(v,int))+
        f'#define RAM_IP {int(peer)}U\n#define DISK_IP {int(guest)}U\n#define DISK_NAME "{guest}"\n')
    wire=(DISK/'slots/lan_vm.inc').read_text()
    (work/'links.inc').write_text('static int peer_ns;\n'+wire[wire.index('static struct rtattr'):wire.index('static void vm_lan')])
    exe=work/'supervisor'
    sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Werror','-static','-s','-I',work,HERE/'supervisor.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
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
           'config/resolv.conf':f'nameserver {peer}\n'.encode(),
           'config/sshd_config':(HERE/'sshd_config').read_bytes(),
           'prepare':(HERE/'prepare.sh').read_bytes(),'config/check':(HERE/'inside.sh').read_bytes()}
    for name,f,h in [('ufs',STORE/MODEL.loader/'pci/g0q_ml030.ko','618bb13b52741305d92350a3879edc50012ae843f047d645606b419c9715f811'),
                     ('sd',BOOT/'sd/sd_mod.ko','0b1b1d7015f82bdffb67df7bfb88346756df70af816d13cc8559a87122d9289a'),
                     ('veth',LAB/'diskroot6/veth/veth.ko','68cd0310a739494b846ee1daaa949b7bb9a961b9b5ca67821a8d4839245fd95b')]:
        blobs[name]=f.read_bytes()
        require(sha(blobs[name])==h,'module '+name)
    for name in ('llc/llc.ko','802/stp.ko','bridge/bridge.ko'):
        blobs[Path(name).stem]=(out/Path(name).name).read_bytes()
    for file in out.glob('*.so*'):
        blobs[('lib/' if file.name.startswith('ld-') else 'lib/aarch64-linux-gnu/')+file.name]=file.read_bytes()
    for file in (out/'mirror').rglob('*'):
        if file.is_file():blobs[str(file.relative_to(out))]=file.read_bytes()
    dirs={'dev','proc','sys','tmp','run','disk','realm','root','bin','etc','config'}
    for k in blobs:dirs.update(str(p) for p in Path(k).parents if p!=Path('.'))
    files=[(k,stat.S_IFDIR|0o755,b'',0,0) for k in sorted(dirs)]
    files.append(('dev/console',stat.S_IFCHR|0o600,b'',5,1))
    for k,data in blobs.items():
        perm=0o120777 if k=='bin/sh' else 0o100555 if k.startswith('lib/ld-') or k in ('init','bin/busybox','ssh','prepare','config/check','config/pressure','config/package-policy') else 0o100400 if k in ('client','config/host') else 0o100444
        files.append((k,perm,data,0,0))
    (work/'boot.cpio').write_bytes(gzip.decompress(model.vm.archive(files)))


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
            else:
                proof.check("B_status_unchanged", other == retained, True)
                proof.check("saved_home", read("/.diskroot/A/home/lab/saved") == b"persistent\n", True)
                status = read("/.diskroot/A/var/lib/dpkg/status")
                installed = set()
                for stanza in status.split(b"\n\n"):
                    fields = dict(line.split(b": ",1) for line in stanza.splitlines()
                                  if line.startswith((b"Package: ", b"Status: ")))
                    if fields.get(b"Status") == b"install ok installed":
                        installed.add(fields[b"Package"])
                for name in ("tree", "dbus-daemon"):
                    proof.check(name + "_installed", name.encode() in installed, True)
            image.unlink()
    return dict(read_only_fsck=True, saved_home=True, packages_on_disk=True, b_status_unchanged=True)


def run(work,mode):
    require(mode in ('test','smoke','cut','recover'),'mode')
    archive(work,mode)
    disk=work/'ufs.raw'
    seed=seed_disk(work)
    if mode!='recover':
        if disk.exists():
            require(disk.is_file() and disk.resolve()==disk and disk.stat().st_nlink==1,'old model')
            disk.unlink()
        model.clone(seed,disk)
    require(disk.is_file() and disk.stat().st_nlink==1 and disk.resolve()==disk,'regular image')
    q=model.vm.retained_qemu()
    require(sha((BOOT/'Image').read_bytes())=='13268266c3ea8d1780d7a45256c9864ed83091a2108445cee89378144e3d9e62','Image')
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2',
          '-m',str(MODEL.ram_mib),'-nodefaults','-no-reboot','-display','none','-serial','stdio','-monitor','none',
          '-nic','none','-device','virtio-rng-pci','-audio','none','-kernel',BOOT/'Image','-initrd',work/'boot.cpio',
          '-append',f'console=ttyAMA0 rdinit=/init panic=1 loglevel=5 lab={mode}',
          '-device','ufs,id=testufs,mcq=off','-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback',
          '-device','ufs-lu,drive=d0,lun=0']
    path=work/(mode+'-'+str(time.time_ns())+'.log')
    print(path,flush=True)
    import selectors
    text=b''
    cut=False
    with Path(os.environ['VM7_LOCK']).open() as lock,path.open('xb',buffering=0) as log,selectors.DefaultSelector() as sel:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with sp.Popen(args,env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C',
                      TMPDIR=os.environ['TMPDIR']),stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.STDOUT) as vm:
            try:
                sel.register(vm.stdout,selectors.EVENT_READ)
                deadline=time.monotonic()+1000
                while sel.select(max(0,deadline-time.monotonic())):
                    data=os.read(vm.stdout.fileno(),32768)
                    if not data:break
                    log.write(data);text+=data
                    if mode=='cut' and b'Unpacking tree' in text:
                        vm.kill();cut=True
                        break
                rc=vm.wait(5)
            finally:
                if vm.poll() is None:vm.kill()
                vm.wait()
    model.compare(seed,disk,False)
    proof.check('interrupted',cut,mode=='cut')
    proof.check('qemu_exit',rc,-9 if cut else 0)
    facts=proof.verify(mode,text,MODEL)
    facts['boot_sha256']=sha((work/'boot.cpio').read_bytes())
    facts['outside_extent_unchanged']=True
    if mode=='recover':
        facts['audit']=audit_recovery(seed,disk)
    (work/(mode+'.json')).write_text(json.dumps(facts,sort_keys=True,indent=2)+'\n')
    print(mode,'PASS',flush=True)


def main():
    init()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','test','cut','recover','smoke','check'])
    p.add_argument('work',nargs='?',type=Path)
    args=p.parse_args()
    work=args.work or Path(tempfile.mkdtemp(prefix='run-',dir=WORK))
    require(work.parent==WORK and work.resolve()==work and work.name.startswith('run-'),'private run')
    print(work,flush=True)
    if args.action=='check':
        for phase in ('test','cut','recover'):
            run(work,phase)
    elif args.action=='prepare':inputs(work)
    else:run(work,args.action)


if __name__=='__main__':main()

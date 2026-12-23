"""Offline FYG8 RAM successor of the final early-ACM candidate and rt02 VM."""
import gzip
import hashlib
import lzma
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

from root import HERE, extract, subtree

SRC = HERE.parents[2]
LAB = SRC.parents[2]
sys.path[:0] = [str(HERE.parent), str(SRC), str(SRC/'scripts/revalidation'), str(SRC/'scripts/host_tools')]
from build_l1 import sk, sha, read, only, require
from acm_early.build_early import compile_init

RAM = LAB/'workspace/private/scratch/ram30'
ARMED = os.environ.get('BV2_RESIDENT_ARMED') == '1'
WORK = RAM.with_name('ram30-armed') if ARMED else RAM
INITRD = 'init.cpio.zst' if ARMED else 'init.cpio.xz'
MAIN = LAB.parent/'android-native-init-lab'
NAME = 's22plus-bv2-early-fsa-board'
SEAL = MAIN/'workspace/private/outputs'/NAME/'sealed'
ACM = LAB.parent/'android-native-init-lab-acm/workspace/private/outputs'
SOURCES = ACM/NAME
DONOR_KERNEL = 'ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591'
DONORS = {'board':'b088921ff9b4703f8e7c285b6c4a805e2ed54450e99c1b8758f90862976a7a7c',
          'vm':'cd7c033cdd8c8b7878e0827f1d8fbaf690fca3923122e55e66f049ccdda8f792'}


def prepare():
    WORK.mkdir(mode=0o700,parents=True,exist_ok=True)
    if ARMED:
        from armed import retain
        retain()
        return
    if not (WORK/'trixie').exists():
        disk = MAIN/'workspace/private/outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs/root.ext4'
        extract(disk,WORK/'trixie')
    if not (WORK/'qemu').exists():
        shutil.copytree(MAIN/'workspace/private/tools/qemu-arm64-10.2.1/root/usr',WORK/'qemu',symlinks=True)
    for name in ('kernel','dtb','delivery.json'):
        if not (WORK/name).exists():
            shutil.copyfile(SEAL/name,WORK/name)
    require(sha(WORK/'kernel')==DONOR_KERNEL and sha(WORK/'delivery.json')==
            'de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648','wrong sealed inputs')
    for name in ('lean','lean_station','early_station_v1','v2_attended_registry'):
        src=MAIN/'workspace/public/src/scripts/revalidation'/f's22plus_{name}.py'
        dest=WORK/'lean'/src.name
        dest.parent.mkdir(mode=0o700,exist_ok=True)
        if not dest.exists():
            shutil.copyfile(src,dest)
        require(sha(src)==sha(dest),'reader changed')
    for kind,src in [('board',SOURCES/'board02'),('vm',SOURCES/'qualification/rt02')]:
        if not (WORK/kind).exists():
            shutil.copytree(src,WORK/kind)
        key=WORK/(kind+'-client')
        if not key.exists():
            sp.run(['ssh-keygen','-q','-t','ed25519','-C','ram-trial','-N','','-f',key],check=True)


def adapt(folder):
    def edit(name, *changes):
        path=folder/name
        s=path.read_text()
        for old,new in changes:
            s=only(s,old,new)
        path.write_text(s)

    # The return owner predates Debian. Track the exact coordinator by pidfd
    # across PID 1 exec and observe its terminal state independently.
    edit('board_guard.inc',
         ('struct life {','struct life {\n    _Atomic uint64_t health;'),
         ('int active=0, observer=-1;', 'int active=0, observer=-1, coordinator=-1;'),
         ('if (!ram_name(&owner,guard_channel)) break;',
          'if (!ram_name(&owner,guard_channel) || (coordinator=syscall(SYS_pidfd_open,owner.child,0))<0) break;'),
         ('{guard_channel,POLLIN,0}};', '{guard_channel,POLLIN,0},{coordinator,POLLIN,0}};'),
         ('int n=poll(p,3,1000);','int n=poll(p,4,250);'),
         ('if (n<0 || p[0].revents','if (n<0 || p[3].revents || p[0].revents'),
         ('if (t>=w.cpu_ms+2000', 'if (!fresh(life->health,now_ms(),5000) || t>=w.cpu_ms+2000'))
    # PID 1 now owns systemd's virtual API mounts. Never admit a block fs.
    edit('ram_guard.h', ('        else if (strcmp(type, "tmpfs")', '''        else if (!strcmp(type,"cgroup2") && !strcmp(path,"/sys/fs/cgroup")) continue;
        else if (!strcmp(type,"securityfs") && !strcmp(path,"/sys/kernel/security")) continue;
        else if (!strcmp(type,"bpf") && !strcmp(path,"/sys/fs/bpf")) continue;
        else if (strcmp(type, "tmpfs")'''))
    live=folder/'board_live.inc'
    text=live.read_text()
    a=text.index('    pid_t parent=getpid(),ssh=fork();')
    b=text.index('    pid_t wire=fork();',a)
    live.write_text(text[:a]+'    pid_t parent=getpid();\n'+text[b:])
    floor='    while (now_ms()<60000) usleep(20000);'
    edit('board_live.inc',
         (' || waitpid(ssh,NULL,WNOHANG))', ')'),
         ('waitpid(ssh,NULL,WNOHANG) ||',''),
         (floor, floor if ARMED else
          '''    while ((!life->health || now_ms()<60000) && now_ms()<103000 && !life->stopped) usleep(20000);
    if (!fresh(life->health,now_ms(),5000) || life->stopped) return 65;'''),
         (' || access("/run/sshd.pid",F_OK)',''),
         ('    uint64_t now=now_ms();\n    if (checked)', '    uint64_t health=life->health, now=now_ms();\n    if (checked)'),
         ('return life->permitted && !m->current.reason', 'return fresh(health,now,5000) && life->permitted && !m->current.reason'),
         ('    life->epoch=start;', '    life->epoch=start; acm_note("service",1);'),
         ('    life->last_ping=now;', '''    life->last_ping=now;
#ifdef STATION_VM
    dprintf(2,"RAM feed %u %lu %lu\\n",step,now,life->health);
#endif'''))
    edit('init.c', ('static int observe(void)', '#include "handoff.inc"\nstatic int observe(void)'),
         ('        if(!announced && life->epoch)', '''        if(life->permitted && guardian_alive() && !life->stopped) enter_debian();
        if(!announced && life->epoch)'''))
    shutil.copyfile(HERE/'handoff.inc',folder/'handoff.inc')


def unpack_initrd(path):
    if ARMED:
        return sp.check_output(['zstd','-dc',path])
    return lzma.decompress(path.read_bytes())


def compress(folder):
    raw=gzip.decompress((folder/'init.cpio.gz').read_bytes())
    image=folder/INITRD
    if not image.exists():
        codec=(['zstd','--ultra','-22','-T1','--check',f'--stream-size={len(raw)}','-c'] if ARMED else
               ['xz','--threads=1','--check=crc32','--arm64','--lzma2=preset=9,dict=32MiB'])
        with image.open('xb') as f:
            sp.run(codec,input=raw,stdout=f,check=True)
    require(unpack_initrd(image)==raw,'changed cpio bytes')
    if ARMED:
        require(image.stat().st_size<=24031232,'initrd overlaps loader')
    print(folder.name,image.suffix[1:].upper(),image.stat().st_size,'newc',len(raw),flush=True)
    if folder.name.startswith('vm-'):
        (folder/'public.sha256').write_text(sha(image))


def build(kind, folder, seconds=1800):
    src=WORK/kind
    virtual=kind=='vm'
    require(seconds==1800 or (ARMED and virtual and seconds==300),'unexpected duration')
    receipt=src/'build-sk02.json'
    require(sha(receipt)==DONORS[kind],'unexpected rendering')
    info=read(receipt)
    require(info['vm']==virtual and info['duration']==1800 and info['scale']==1 and
            info['wire']=='BV21' and info['archive']==sha(src/'init.cpio.gz') and
            info['kernel']==DONOR_KERNEL and info['dtb']==sha(WORK/'dtb'),'wrong donor')
    folder.mkdir(mode=0o700)
    for name,digest in info['generated'].items():
        require(sha(src/name)==digest,'generated input changed')
        shutil.copyfile(src/name,folder/name)
    if virtual:
        require(info['credentials']=='PUBLIC_VM','private VM inputs')
        shutil.copytree(src/'keys',folder/'keys')
    adapt(folder)
    if ARMED:
        from armed import overlay
        overlay(folder,virtual)
    flags=['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'] if virtual else []
    compile_init(folder,seconds,flags)
    ram=sk.unpack((src/'init.cpio.gz').read_bytes())
    if virtual and ARMED:
        from armed import model
        model(ram)
    for name in ('hostkey','ssh.conf'):
        del ram[name]
    ram['init']=((folder/'init').read_bytes(),*ram['init'][1:])
    rules,*meta=ram['l1.nft']
    rules=only(rules.decode(),'{ 47649, 8080 }','{ 47649, 8080, 8081, 2222 }')
    ram['l1.nft']=(only(rules,'{ 2222, 8080 }','{ 2222, 8080, 8081 }').encode(),*meta)
    ram.update(subtree(WORK/'trixie',WORK/(kind+'-client.pub')))
    if virtual:
        for name,(data,*meta) in list(ram.items()):
            if name.startswith("debian/etc/systemd/system/resident-"):
                ram[name]=(data.replace(b"StandardError=journal",b"StandardError=tty\nTTYPath=/dev/ttyAMA0"),*meta)
    # New signed station context. No old boot decision is reusable.
    tag=hashlib.sha256(b'BV2-RAM-SYSTEMD-30M\0'+ram['init'][0]+ram['debian/etc/ssh/lab.pub'][0]).digest()
    ram['identity/binding']=(tag,*ram['identity/binding'][1:])
    if virtual:
        (folder/'keys/binding').write_bytes(tag)
    blob=sk.archive(ram)
    (folder/'init.cpio.gz').write_bytes(blob)
    compress(folder)
    print(kind, 'archive',len(blob),'uncompressed files',sum(len(v[0]) for v in ram.values()),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    prepare()
    kind=sys.argv[1]
    require(kind in DONORS,'vm or board')
    build(kind,WORK/(kind+'-final'))

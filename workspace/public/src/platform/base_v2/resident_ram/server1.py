"""Offline server1 build. Retain the exact armed init and storage-disabled kernel."""
import gzip
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

os.environ['BV2_RESIDENT_ARMED'] = '1'
import ram_build as base
from ram_build import LAB, HERE, RAM, MAIN, INITRD, only, sk, sha, require
from root import LIB, needed

WORK = base.WORK = RAM.with_name('server1')
ARM = LAB.parent/'android-native-init-lab-resident/workspace/private/scratch/ram30-armed'
TREE = LAB.parent/'android-native-init-lab-dtmem/workspace/private/outputs/rdx-pair/B/delivery/dtb'
DEST = LAB/'workspace/private/outputs/server1'
U = 'etc/systemd/system/'
INPUT = {'vm':'a509e25b2bf2c4b2d8deef26eb49bf8a9307413d8a688ecbf7532e85effa7075',
         'board':'32918c7d54518a77e563e978d28d031dcf93e86c7599be30713135b0c162f673'}


def prepare():
    import delivery
    WORK.mkdir(exist_ok=True)
    for name, src, digest in [
        ('Image', ARM/'Image','3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca'),
        ('dtb', TREE, '72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e'),
        ('delivery.json', ARM/'delivery.json','de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648')]:
        if not (WORK/name).exists():
            shutil.copyfile(src, WORK/name)
        require(sha(WORK/name) == digest, 'wrong donor '+name)
    for name in ('board-client.pub','vm-client'):
        if not (WORK/name).exists():
            shutil.copyfile(ARM/name,WORK/name)
        require(sha(WORK/name)==sha(ARM/name),'lab key mismatch')
    delivery.prepare_reader()
    dest = WORK/'extra'
    if not dest.exists():
        dest.mkdir()
        files = ['usr/bin/'+x for x in ('journalctl','ss','top','ip','ps')]
        files += ['usr/share/terminfo/'+x for x in ('x/xterm','x/xterm-256color','l/linux','v/vt100')]
        with (dest/'extract.log').open('xb') as log:
            sp.run(['debugfs','-f','-', LAB/'workspace/private/hdvm/base.ext4'], cwd=dest, check=True,
                   input=''.join(f'dump /{f} {Path(f).name}\n' for f in files).encode(),stdout=log,stderr=log)


def overlay(ram, src):
    import honey_ram as honey
    # Reuse the passive-only package. Restore all health and key dependencies verbatim.
    old = dict(ram)
    honey.WORK = RAM
    honey.overlay(ram,src,RAM/'board-final/package')
    for path in ('probe.sh','keys.sh',U+'resident.target'):
        ram['debian/'+path] = old['debian/'+path]

    def put(name, data=b'', mode=0o100644):
        parent = name.rpartition('/')[0]
        if parent and 'debian/'+parent not in ram:
            put(parent, mode=0o40755)
        ram['debian/'+name] = (data.encode() if isinstance(data,str) else data,mode,0,0,0)

    def get(name):
        return ram['debian/'+name][0].decode()

    # Existing L1 clock worker has no authenticated UTC source. Deny its NTP traffic.
    rules, *meta = ram['l1.nft']
    rules = only(rules.decode(), 'udp sport { 48479, 123 }', 'udp sport 48479')
    ntp, = [line for line in rules.splitlines(True) if 'udp dport 123 ' in line]
    ram['l1.nft'] = (only(rules,ntp,'').encode(),*meta)
    # No tmpfiles-setup on this target. Give lab read access to the first
    # file and make later journal rotations inherit the same group.
    put('journal-group.sh','''/usr/bin/busybox chgrp -R systemd-journal /run/log/journal
/usr/bin/busybox chmod 2750 /run/log/journal/*
''')
    put('etc/group', only(get('etc/group'),'systemd-journal:x:999:', 'systemd-journal:x:999:lab'))
    put('etc/ssh/sshd_config',get('etc/ssh/sshd_config')+
        'SetEnv PATH=/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin\n')
    put('usr/bin/labctl','#!/bin/sh\nexec /usr/bin/python3 -IB /server1_admin.py client "$@"\n',0o100755)
    put('usr/local/bin/systemctl','#!/bin/sh\nexec /usr/bin/labctl "$@"\n',0o100755)
    put('server1_admin.py',(HERE/'server1_admin.py').read_bytes())
    for cmd in 'tar date wc tail cut free hostname sed awk timeout'.split():
        put('usr/bin/'+cmd,'busybox',0o120777)

    libs = ARM/'trixie/libs/aarch64-linux-gnu'
    def elf(name, path):
        require(path.resolve(strict=True).is_relative_to(path.parent.resolve()),'foreign ELF')
        put(name,path.read_bytes(),0o100755)
        for lib in needed(path):
            if 'debian/'+LIB+'/'+lib not in ram and 'debian/'+LIB+'/systemd/'+lib not in ram:
                elf(LIB+'/'+lib, libs/lib)
    for exe in ('journalctl','ss','top','ip','ps'):
        elf('usr/bin/'+exe, WORK/'extra'/exe)
    for term in ('xterm','xterm-256color','linux','vt100'):
        put('usr/share/terminfo/'+term[0]+'/'+term,(WORK/'extra'/term).read_bytes())
    py = RAM/'py/python3.13'
    for path in sorted((py/'sqlite3').glob('*.py')):
        put('usr/lib/python3.13/sqlite3/'+path.name,path.read_bytes())
    sqlite, = (py/'lib-dynload').glob('_sqlite3.*.so')
    elf('usr/lib/python3.13/lib-dynload/'+sqlite.name,sqlite)

    put(U+'resident.target',get(U+'resident.target')+'Wants=server1-admin.socket server1-logs.socket\n')
    # Keep optional mounts out of resident-keys and the watchdog's five-unit probe.
    put('honey-mount.sh','''mkdir -p /var/lib/hdlogs /var/lib/hdstore
mount -t tmpfs -o size=8m,nr_inodes=256,nodev,nosuid,noexec,nosymfollow,mode=0755 tmpfs /var/lib/hdlogs
mount -t tmpfs -o size=1m,nr_inodes=32,nodev,nosuid,noexec,nosymfollow,mode=0700 tmpfs /var/lib/hdstore
''')
    put(U+'honey-data.service','''[Unit]
DefaultDependencies=no
After=resident-keys.service
Requires=resident-keys.service
[Service]
Type=oneshot
ExecStart=/bin/sh -e /honey-mount.sh
RemainAfterExit=yes
''')
    for name, cpu, mem in [('resident-ssh',3,256),('resident-http',2,64),
                           ('honey-app',1,160),('honey-proxy',2,48)]:
        path = U+name+'.service'
        text = get(path)
        if name.startswith('honey'):
            text = text.replace('resident-keys.service','honey-data.service')
            text = only(text, 'Restart=no','Restart=on-failure\nRestartSec=2s')
            text = only(text,'[Unit]','[Unit]\nConditionPathExists=/run/server1.utc')
            text = text.replace('Requires=honey-app.service','Wants=honey-app.service')
            text = re.sub(r'^CPUQuota=.*\n', '', text, flags=re.M)
        else:
            text += f'MemoryMax={mem}M\n'
        put(path,text+f'AllowedCPUs={cpu}\n')
    put(U+'honey.slice',only(get(U+'honey.slice'),'CPUQuota=75%\n',''))
    for role, user in [('admin','root'),('logs','hdapp')]:
        unit = 'server1-'+role
        setup = 'ExecStartPre=/bin/sh -e /journal-group.sh\n' if role=='admin' else ''
        put(U+unit+'.socket',f'''[Unit]
DefaultDependencies=no
After=systemd-journald.service
[Socket]
{setup}ListenStream=/run/{unit}.sock
Accept=yes
MaxConnections=2
SocketUser=lab
SocketMode=0600
''')
        put(U+unit+'@.service', f'''[Unit]
DefaultDependencies=no
[Service]
User={user}
ExecStart=/usr/bin/python3 -IB /server1_admin.py {role}
StandardInput=socket
StandardOutput=socket
StandardError=journal
NoNewPrivileges=yes
CapabilityBoundingSet={'CAP_SYS_TIME' if role=='admin' else ''}
RestrictAddressFamilies=AF_UNIX
RuntimeMaxSec=15s
MemoryMax=64M
AllowedCPUs=1
TasksMax=6
UMask=0077
''')
    require(all(ram[k] == v for k,v in old.items() if not k.startswith('debian/')
                and k != 'l1.nft'), 'early change')
    for name in ('probe.sh','keys.sh','etc/ssh/lab.pub'):
        require(ram['debian/'+name] == old['debian/'+name], 'resident drift')


def build(kind):
    prepare()
    src = ARM/(kind+'-final')
    out = WORK/src.name
    out.mkdir(exist_ok=True)
    for name in ('init','board.inc','peer_constants.h'):
        shutil.copyfile(src/name,out/name)
    raw = (src/'init.cpio.gz').read_bytes()
    require(sha(src/INITRD)==INPUT[kind] and base.unpack_initrd(src/INITRD)==gzip.decompress(raw),'donor drift')
    ram = sk.unpack(raw)
    overlay(ram, out)
    tag = hashlib.sha256(b'server1\0'+(WORK/'dtb').read_bytes()+sk.archive(ram)).digest()
    ram['identity/binding'] = (tag,*ram['identity/binding'][1:])
    if kind=='vm':
        shutil.copytree(src/'keys',out/'keys',dirs_exist_ok=True)
        (out/'keys/binding').write_bytes(tag)
    (out/'init.cpio.gz').write_bytes(sk.archive(ram))
    raw = gzip.decompress((out/'init.cpio.gz').read_bytes())
    with (out/INITRD).open('wb') as f:
        sp.run(['zstd','--ultra','-22','-T1','--check',f'--stream-size={len(raw)}','-c'],input=raw,stdout=f,check=True)
    require(base.unpack_initrd(out/INITRD)==raw,'bad zstd')
    print(kind, (out/INITRD).stat().st_size, sha(out/INITRD),flush=True)
    require((out/INITRD).stat().st_size <= 24031232, 'placement')
    if kind=='vm':
        (out/'public.sha256').write_text(sha(out/INITRD))


def wrong_peer(src):
    # slirp maps even a second loopback client to the same emulated gateway.
    # Bind only the test port to the other NIC's PC. Keep all other traffic
    # and the same clients, application and default drops. No guest egress.
    ram=sk.unpack((src/'init.cpio.gz').read_bytes())
    data,*meta=ram['l1.nft']
    rules=data.decode()
    rows=[line for line in rules.splitlines() if 'ip saddr ' in line and '18080' in line]
    require(len(rows)==2,'missing listener rules')
    for line,other in zip(rows,rows[::-1]):
        peer=other.split('ip saddr ')[1].split()[0]
        prefix, suffix=line.split('ip saddr ')
        second=prefix+'ip saddr '+peer+' tcp dport 18080'+suffix.split(' }',1)[1]
        rules=only(rules,line,line.replace(', 18080','')+'\n'+second)
    return (rules.encode(),*meta)


def fixtures(negative=False):
    # Concatenated newc only in the disposable guest. The board has no fault hook.
    src = WORK/'vm-final'
    require(sha(src/INITRD)==(src/'public.sha256').read_text(),'VM archive changed')
    for name,script in [('stress',b'/bin/sh /stress.sh </dev/null >&2 2>&1 &\n'),
                        ('http',b"""cd /sys/fs/cgroup/system.slice/resident-http.service
echo 1 >cgroup.freeze
while ! grep -qx 'frozen 1' cgroup.events; do sleep .05; done
echo 'RAM frozen HTTP'
""")]:
        if negative and name=='stress':
            continue
        if negative:
            name = 'denied'
            script = b'/bin/sh /denied.sh </dev/null >&2 2>&1 &\n'
        out = WORK/('vm-'+name)
        out.mkdir(exist_ok=True)
        for file in ('board.inc','peer_constants.h'):
            shutil.copyfile(src/file,out/file)
        shutil.copytree(src/'keys',out/'keys',dirs_exist_ok=True)
        rows = {'debian/fault.sh':(script,0o100644,0,0,0)}
        if negative:
            rows['l1.nft'] = wrong_peer(src)
            wait = b'while [ ! -f /home/lab/freeze ]; do sleep .2; done\n'
            rows['debian/denied.sh'] = (wait+(HERE/'server1_fault.sh').read_bytes().split(b'done\n')[-1],0o100644,0,0,0)
        if name=='stress':
            rows['debian/stress.sh'] = ((HERE/'server1_fault.sh').read_bytes(),0o100644,0,0,0)
        (out/INITRD).write_bytes((src/INITRD).read_bytes()+sk.archive(rows))
        (out/'public.sha256').write_text(sha(out/INITRD))


def loader():
    import struct
    from s22plus_native_records_v3 import publish, pin
    sys.path[:0] = [str(RAM/'support/python-deps'),str(base.SRC/'mainline/s22plus_canary_h0')]
    import build_loader
    import qualify_loader
    from prepare import fixed_reservations, nodes, ranges, memreserve, RDX_NODE
    dest = WORK/'carrier'
    dest.mkdir()
    kernel = RAM/'kernel-build'
    config = pin(kernel/'.config')
    tree, image, guest = WORK/'dtb', WORK/'Image', WORK/'board-final'
    live = MAIN/'workspace/private/outputs/s22plus-abl-dt-d0-20261027-1/live.fdt'
    require(config['sha256']=='8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934'
            and sha(image)==sha(kernel/'arch/arm64/boot/Image')
            and sha(guest/'init')=='3c32746add4e48f83737a5efd2c36beff118ff5d13c997894a26c9e14ca881d7',
            'armed kernel or init')
    original = nodes(ARM/'dtb')
    changes = original.pop(RDX_NODE)
    require(changes['no-map']==b'' and struct.unpack('>QQ',changes['reg'])[1]==173<<20
            and original==nodes(tree) and memreserve(ARM/'dtb')==memreserve(tree)
            and sha(tree)==sha(TREE),'not B')
    banks, = [ranges(n['reg']) for n in original.values() if n.get('device_type')==b'memory\0']
    prep = publish(dest/'prepared.json', dict(kernel_build=str(kernel), live_fdt=pin(live),
                   config_sha256=config['sha256'], dtb_sha256=sha(tree), memory_banks=banks,
                   candidate_reservations=fixed_reservations(original)))
    header = image.read_bytes()[:64]
    offset,size,flags = struct.unpack_from('<QQQ',header,8)
    require(header[56:60]==b'ARM\x64' and offset==0 and size>=image.stat().st_size and flags==10,'Image header')
    publish(dest/'kernel-1-result.json', dict(image=str(image), sha256=sha(image), runtime_size=size,
            text_offset=offset, flags=flags, config_sha256=config['sha256'],
            command=dict(prepared_sha256=prep['sha256'],script=pin(Path(__file__)))))
    publish(dest/'result.json',dict(vm=False, dtb=pin(tree), initrd_address=build_loader.INITRD,
            kernel_release=(kernel/'include/config/kernel.release').read_text().strip(),
            inputs=[config,pin(guest/'init'),pin(RAM/'board/transport',maximum=32<<20)], initramfs=pin(guest/INITRD,maximum=32<<20)))
    build_loader.build(RAM/'support',dest,dest,dest/'loader',rdx_h0=True)
    qualify_loader.qualify(dest/'loader',dest/'loader-tests')


def pack():
    import package
    import delivery
    _, peer = delivery.reader()
    package.pack()
    delivery.create(WORK/'board-final',WORK/'carrier/package',DEST,peer.station.ARMED_STUDY)


if __name__ == '__main__':
    os.umask(0o077)
    os.environ.update(TMPDIR=str(WORK),GIT_OPTIONAL_LOCKS='0',DEBUGINFOD_URLS='')
    if sys.argv[1] in INPUT:
        build(sys.argv[1])
    else:
        {'loader':loader,'pack':pack,'fixtures':fixtures,'denied':lambda:fixtures(True)}[sys.argv[1]]()

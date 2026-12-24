"""Offline y2q 1.3. Use a new workspace/private/analysis/OUT each time.

python3 -B build.py OUT short PINNED_SHORT OPERATOR_PUBLIC
python3 -B build.py OUT half-hour PINNED_SHORT OPERATOR_PUBLIC NEW_SHORT

The optional last directory shares a still-unpruned kernel build. The donor
is a private data archive, never an imported source. Without a live input
link, provision OUT/input with the pinned station assets first. No phone I/O.
"""
import base64
import fcntl
import ipaddress as ip
import json
import os
import shutil
import subprocess as sp
import sys
from pathlib import Path

if __name__=='__main__':
    work=Path(sys.argv[1]).resolve()
    if work.parent!=Path(__file__).resolve().parents[5]/'private/analysis':
        raise SystemExit('check=work value=outside limit=private_analysis')
    work.mkdir(mode=0o700,exist_ok=True)

import ramdisk as r
import kernel as b
from config import DURATIONS, IMAGE, HASH, flags, pins, INTERVAL, RETURN_MARGIN, RUNTIMES, LOCKS
from loader.container import parse_ap_tar_md5, split_boot

p, c, src, inputs = r.d, r.c, b.src, r.station
base = r.here
assert __debug__ and (__name__!='__main__' or not (p/'packaged').exists())
os.environ.update(TMPDIR=str(p/'tmp'), KBUILD_BUILD_USER='lab',
                  KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                  KBUILD_BUILD_TIMESTAMP='2026-12-24 00:00:00 UTC')


def identity(donor):
    r.old=r.unpack((inputs/'station.cpio').read_bytes())
    r.identity()
    # Peers are compiled into the reviewed Image. Regenerate both MACs.
    link=(donor/'link.env').read_text().splitlines()[:2]+(p/'link.env').read_text().splitlines()[2:]
    (p/'link.env').write_text(''.join(line+'\n' for line in link))
    r.identity()


def prepare(donor):
    assert json.loads((inputs/'manifest.json').read_text()) == {
        str(f.relative_to(inputs)):r.sha(f) for f in inputs.rglob('*')
        if f.is_file() and f != inputs/'manifest.json'}
    archive = inputs/'linux-7.2.11.tar.xz'
    assert r.sha(archive) == 'fd0fc479f983a8c05313f13e9c36330fe6651cf725396748c40d5cd93fa1e6a4'
    (p/'stock').mkdir(exist_ok=True)
    shutil.copyfile(inputs/'dtbo',p/'stock/dtbo')
    identity(donor)
    src.mkdir()
    b.run('tar','-xf',archive,'-C',src,'--strip-components=1')
    b.board()
    for patch in sorted((base/'patches').glob('0[1-4]-*.patch')):
        b.apply(patch)
    shutil.copytree(base/'init',src/'init',dirs_exist_ok=True)
    shutil.copyfile(c/'peers.h',src/'init/peers.h')


def locked_build(donor):
    fd=os.open(LOCKS/'jobs/kbuild.lock',os.O_NOFOLLOW|os.O_CREAT|os.O_RDWR,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        build(donor)
    finally:
        os.close(fd)


def build(donor):
    prepare(donor)
    # Reuse the byte-exact reviewed board Image. "rebuild" regenerates
    # both images when changing a source or cross compiler.
    if sys.argv[2]=='rebuild':
        b.kernel('board',flags=flags,pins=pins)
    else:
        loader=runtime(donor,loader_only=True)
        dest=p/'obj-board'/IMAGE
        dest.parent.mkdir(parents=True)
        dest.write_bytes(loader[-8902664:])
        assert r.sha(dest)==HASH['board']
        for file in ('.config','System.map'):
            shutil.copyfile(donor/'obj-board'/file,p/'obj-board'/file)
        assert r.sha(p/'obj-board/.config')==pins['board']
    b.apply(base/'patches/05-fixture.patch')
    b.apply(base/'patches/06-guest.patch')
    b.kernel('model',flags=flags,pins=pins)
    (c/'kernel-build').symlink_to('../obj-board')


def runtime(donor,loader_only=False):
    """Pinned private Debian/firmware/application input. Never unpack on the host."""
    ap=donor/'packaged/AP.tar.md5'
    boot_pin,rd_pin=RUNTIMES[r.sha(ap)]
    _,member=parse_ap_tar_md5(ap.read_bytes())
    assert r.sha(inputs/'lz4')=='4be960d6f6b0d7ef69e01a9e1a056591c17b8687e9851db128018b2ac5f01da0'
    boot=sp.check_output([inputs/'lz4','-dq','-c'],input=member)
    assert r.hashlib.sha256(boot).hexdigest()==boot_pin
    _,loader,rd,_=split_boot(boot)
    assert r.hashlib.sha256(rd).hexdigest()==rd_pin
    if loader_only:
        return loader
    return dict(r.read(sp.check_output(['zstd','-dc'],input=rd)))


def parse(data, *, verify=True):
    if len(data)>65536 or b'\x00' in data:
        raise ValueError('invalid operator list')
    result=[]
    for raw in data.split(b'\n'):
        line=raw.strip(b' \r\t')
        if not line or line.startswith(b'#'):
            continue
        words=line.split(None,2)
        if len(words)<2 or len(line)>4096 or any(c<32 and c!=9 for c in line):
            raise ValueError('bad key line')
        kind,enc=words[:2]
        if kind not in (b'ssh-ed25519',b'ssh-rsa',b'ecdsa-sha2-nistp256',b'ecdsa-sha2-nistp384',b'ecdsa-sha2-nistp521'):
            raise ValueError('unsupported public key format or options')
        decoded=base64.b64decode(enc,validate=True)
        key=kind+b' '+enc+b'\n'
        if (not decoded.startswith(len(kind).to_bytes(4,'big')+kind)
                or base64.b64encode(decoded)!=enc or key in result or len(result)>=32):
            raise ValueError('invalid or duplicate key')
        if verify:
            from cryptography.hazmat.primitives.serialization import load_ssh_public_key, Encoding, PublicFormat
            public=load_ssh_public_key(key.strip())
            if (public.public_bytes(Encoding.OpenSSH,PublicFormat.OpenSSH)!=key.strip()
                    or kind==b'ssh-rsa' and public.key_size<2048):
                raise ValueError('invalid public key')
        result.append(key)
    return b''.join(result)


def reuse(donor,short):
    identity(donor)
    assert (short/'candidate/peers.h').read_bytes()==(c/'peers.h').read_bytes()
    assert (short/'input').resolve()==inputs.resolve()
    shutil.copyfile(short/'candidate/board.dtb',c/'board.dtb')
    (p/'stock').mkdir()
    shutil.copyfile(inputs/'dtbo',p/'stock/dtbo')
    for mode in pins:
        obj='obj-'+mode
        (p/obj/IMAGE).parent.mkdir(parents=True)
        for file in (IMAGE,'.config','System.map'):
            shutil.copyfile(short/obj/file,p/obj/file)
    (c/'kernel-build').symlink_to('../obj-board')


def key(name):
    k=p/'keys'/name
    if not k.exists():
        b.run('ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',k)
    return k


def make(donor,public,profile,fast):
    cap=DURATIONS[profile]
    epoch=1798070400
    dt=c/'board.dtb'
    if profile!='short':
        b.run('fdtput','-tu',dt,'/','samsung,server-seconds',str(cap))
    (p/'duration').write_text(f'{cap}\n')
    (p/'return_seconds').write_text(f'{cap+RETURN_MARGIN}\n')
    rows=runtime(donor)
    g=base/'guest'
    def put(path,data,mode=0o644):
        rows[path]=(data if isinstance(data,bytes) else data.encode(),0o100000|mode,0,0,0)
    def script(name):
        return ((g/name).read_text().replace('@LIFE@',str(cap+8)).replace('@CAP@',str(cap))
                .replace('@INTERVAL@',str(INTERVAL)).replace('@SHORT@',str(DURATIONS['short'])))
    operator=parse(public.read_bytes())
    assert operator and rows['seed/etc/ssh/lab.pub'][0]==parse((donor/'keys/ct-operator.pub').read_bytes()+operator)
    assert rows['etc/lan-pc'][0].strip()==r.unpack((inputs/'station.cpio').read_bytes())['etc/station.pc'][0].strip()
    h=key('ct-host')
    user=key('ct-operator')
    for path,pathkey in [('etc/ssh/host','host.openssh'),('seed/etc/ssh/host','ct-host')]:
        assert rows[path][0]!=(r.keys/pathkey).read_bytes()
        put(path,(r.keys/pathkey).read_bytes(),0o600)
    put('seed/etc/ssh/lab.pub',parse(user.with_suffix('.pub').read_bytes()+operator))
    (r.keys/'ct-known').write_bytes(b'ct1 '+h.with_suffix('.pub').read_bytes())
    put('etc/test-known',(r.keys/'ct-known').read_bytes())
    put('etc/ssh/lab.pub',(r.keys/'client.pub').read_bytes())
    put('etc/build-epoch',f'{epoch}\n')
    r.init()
    put('init',(c/'ramfs/init').read_bytes(),0o755)
    assert rows['usr/bin/memlat'][0]==(c/'ramfs/memlat').read_bytes()
    for name in ('keeper','probe'):
        b.run('aarch64-linux-gnu-gcc','-Os','-Wall','-Wextra','-Werror','-s',g/(name+'.c'),'-o',p/name)
        b.run('file',p/name)
        put('seed/probe' if name=='probe' else name,(p/name).read_bytes(),0o700)
    b.run('file',c/'ramfs/init')
    put('keys.sh','mkdir -p /run/sshd\n/usr/bin/snapshot || :\n',0o700)
    for name in ('ct1-read','outage','telemetry','supervise','testpeer','periodic','snapshot','harden','panel','heartbeat','klog'):
        put('usr/bin/'+name,script(name),0o755 if name in ('ct1-read','panel','heartbeat','klog') else 0o700)
    for name in ('observe.py','inside','ct-step'):
        put('seed/'+name,script(name),0o755)
    for name in ('offset.py','selftest.py'):
        put(name,script(name))
    put('etc/inner-sshd.conf',script('sshd_config'))
    put('seed/etc/ssh/sshd_config',script('sshd_config'))
    for kind,prefix in [('inner','seed/'),('outer','')]:
        for unit in sorted((base/'units'/kind).iterdir()):
            put(prefix+'etc/systemd/system/'+unit.name,unit.read_bytes())
    for path in ('usr/bin/lease','repair.sh','usr/bin/stage','usr/bin/station'):
        put(path,script(Path(path).name).replace('@NETMASK@',str(ip.IPv4Network((0,24)).netmask)),rows[path][1]&0o777)
    for name,path in [('nettime.py','nettime.py'),('banner.py','seed/banner.py'),
                      ('retention.py','seed/opt/honeydispatch/retention.py'),
                      ('journald.conf','seed/etc/systemd/journald.conf')]:
        put(path,(base/'shared'/name).read_bytes())
    special=[(0,8),(10,8),(100*256+64,10),(127,8),(169*256+254,16),(172*256+16,12),
             (192*256+168,16),(198*256+18,15),(224,3)]
    ranges=', '.join(str(ip.IPv4Network((n<<(24 if bits<=8 else 16),bits),strict=False)) for n,bits in special)
    put('usr/bin/net',script('net').replace('PRIVATE_NETS',ranges),0o755)
    for client in ('ct1-client','s20'):
        shutil.copyfile(base/'client.py',p/client)
        (p/client).chmod(0o700)
    raw=r.archive(rows)
    assert dict(r.read(raw))==rows
    packed=sp.check_output(['zstd','-q','-T1','-3' if fast else '-19','--check','-c'],input=raw)
    assert sp.check_output(['zstd','-dc'],input=packed)==raw
    (p/'test.zst' if fast else c/'initrd.gz').write_bytes(packed)
    print('profile',profile,'seconds',cap,'files',len(rows),'raw',len(raw),'packed',len(packed))
    if not fast:
        for target in pins:
            assert r.sha(p/('obj-'+target)/'.config')==pins[target]
            assert r.sha(p/('obj-'+target)/IMAGE)==HASH[target]
        b.package(p)


def main():
    os.nice(10)
    (p/'tmp').mkdir(exist_ok=True)
    action=sys.argv[2]
    if action=="plan":
        from power import plan
        (p/"power.patch").write_text(plan(sys.argv[3]))
        return
    donor=Path(sys.argv[3]).resolve(strict=True)
    if not inputs.exists():
        inputs.symlink_to((donor/'input').resolve(strict=True))
    if action in DURATIONS:
        if len(sys.argv)==6:
            reuse(donor,Path(sys.argv[5]))
        elif len(sys.argv)==5:
            locked_build(donor)
        else:
            raise SystemExit('check=arguments value=wrong_count limit=OUT,profile,donor,public,[shared]')
        make(donor,Path(sys.argv[4]),action,False)
    elif action in ('kernel','rebuild'):
        locked_build(donor)
    elif action=='reuse':
        reuse(donor,Path(sys.argv[4]))
    elif action in ('fast','pack'):
        make(donor,Path(sys.argv[4]),sys.argv[5],action=='fast')
    else:
        raise SystemExit('check=action value=unknown limit=profile,plan,kernel,rebuild,reuse,fast,pack')


if __name__=='__main__':
    main()

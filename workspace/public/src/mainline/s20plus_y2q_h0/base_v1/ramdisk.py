"""Deterministic RAM root from private Debian and station assets and a per-build identity."""
from pathlib import Path
import gzip
import hashlib
import ipaddress
import json
import os
import re
import secrets
import subprocess as sp
import sys
import debian as root

here = Path(__file__).resolve().parent
y = here
os.umask(0o077)
d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d.parent == here.parents[4]/'private/analysis'
station = armed = d/'input'
c = d/'candidate'
keys = d/'keys'
(c/'ramfs').mkdir(exist_ok=True, parents=True)


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def unpack(data):
    result = {}
    while data[:6] == b'070701':
        h = [int(data[n:n+8],16) for n in range(6,110,8)]
        name = data[110:109+h[11]].decode().removeprefix('./')
        start = (110+h[11]+3)&~3
        if name == 'TRAILER!!!':
            return result
        assert name not in result and '..' not in Path(name).parts and not name.startswith('/')
        result[name] = (data[start:start+h[6]],h[1],h[2],h[3],h[10])
        data = data[(start+h[6]+3)&~3:]
    raise ValueError('bad newc')


def archive(rows):
    out = bytearray()
    for i,(name,(data,mode,uid,gid,minor)) in enumerate([*sorted(rows.items()),('TRAILER!!!',(b'',0,0,0,0))],1):
        name = name.encode()+b'\0'
        major = 5 if mode >> 12 == 2 else 0
        fields = [i,mode,uid,gid,2 if mode >> 12 == 4 else 1,0,len(data),0,0,major,minor,len(name),0]
        out.extend(b'070701'+''.join('%08x'%n for n in fields).encode()+name)
        out.extend(bytes(-len(out)%4))
        out.extend(data)
        out.extend(bytes(-len(out)%4))
    return bytes(out)


def identity():
    if not keys.exists():
        keys.mkdir(mode=0o700)
        for key in ['host.openssh','client']:
            sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','','-f',keys/key],check=True)
        (keys/'known_hosts').write_bytes(b'y2q-ram '+(keys/'host.openssh.pub').read_bytes())
        net = ipaddress.IPv4Network(((10 << 24) + secrets.randbelow(1 << 22)*4, 30))
        def mac():
            return (b'\x02'+secrets.token_bytes(5)).hex(':')
        env = dict(DEVICE_IP=net[2],HOST_IP=net[1],DEVICE_MAC=mac(),HOST_MAC=mac())
        assert env['DEVICE_MAC'] != env['HOST_MAC']
        (d/'link.env').write_text(''.join(f'{k}={v}\n' for k,v in env.items()))
        (c/'build-id.h').write_text('#define Y2Q_BUILD_ID "'+secrets.token_hex(16)+'"\n')
    link = dict(x.split('=',1) for x in (d/'link.env').read_text().splitlines())
    (c/'link.h').write_text(''.join(f'#define {k} "{v}"\n' for k,v in link.items()))
    peers = dict(USB_PC=link['HOST_IP'],USB_SELF=link['DEVICE_IP'],WIFI_PC=old['etc/station.pc'][0].decode().strip())
    assert len(set(peers.values())) == 3 and all(ipaddress.IPv4Address(v).is_private for v in peers.values())
    (c/'peers.h').write_text(''.join(f'#define {k} {int(ipaddress.IPv4Address(v))}U\n' for k,v in peers.items()))


def init():
    for name, opt in [('init','-Os'), ('memlat','-O3')]:
        sp.run(['aarch64-linux-gnu-gcc',opt,'-static','-s','-ffunction-sections','-fdata-sections',
                '-Wl,--gc-sections','-Wall','-Wextra','-Werror','-I',c,here/'userspace'/(name+'.c'),
                '-o',c/'ramfs'/name],check=True)


def userland():
    rows = {k[7:]:v for k,v in root.subtree(armed/'trixie',keys/'client.pub').items() if k.startswith('debian/')}
    def file(name,data,mode=0o644):
        rows[name] = (data if isinstance(data,bytes) else data.encode(),0o100000|mode,0,0,0)
    def edit(name,a,b):
        data = rows[name][0].decode()
        assert a in data
        file(name,data.replace(a,b))
    file('etc/ssh/host',(keys/'host.openssh').read_bytes(),0o600)
    file('keys.sh','mkdir -p /run/sshd\n')
    rows['.'] = (b'',0o40755,0,0,0)
    rows['config'] = old['config']
    rows['dev/console'] = old['dev/console']
    rows['etc/station.conf'] = old['etc/station.conf']
    assert rows['etc/station.conf'][1:] == (0o100600,0,0,0)
    file('init',(c/'ramfs/init').read_bytes(),0o755)
    for name,row in old.items():
        if name.startswith('lib/firmware'):
            rows['usr/'+name] = row
        elif name.startswith(('lib/libnl-', 'lib/libnl-route-', 'lib/libnl-genl-', 'lib/libpcsclite.', 'lib/libtinfo.', 'lib/libreadline.', 'lib/libdbus-', 'lib/libsystemd.')):
            rows.setdefault(root.LIB+'/'+name[4:],row)
        elif name.startswith('bin/') and (row[1] >> 12 == 10 or name[4:] in ['wpa_cli','wpa_supplicant','iw']):
            rows.setdefault('usr/'+name,row)
    file('usr/bin/stage',(here/'userspace/stage').read_bytes(),0o700)
    file('usr/bin/lease',(here/'userspace/dhcp-hook').read_bytes(),0o700)
    for name in ['station','status','panel','klog','heartbeat']:
        file('usr/bin/'+name,(here/"userspace"/name).read_bytes(),0o755)
    units = 'etc/systemd/system/'
    edit(units+'resident.target','[Unit]','[Unit]\nWants=resident-station.service')
    file(units+'resident-station.service','''[Unit]
DefaultDependencies=no
After=resident-ssh.service resident-http.service
[Service]
Type=oneshot
RemainAfterExit=yes
UMask=0077
ExecStart=/bin/station
TimeoutStartSec=155
StandardOutput=null
StandardError=null
''')
    for key in ['usr/bin/wpa_cli','usr/bin/wpa_supplicant','usr/bin/iw','usr/bin/lease','usr/bin/stage']:
        assert key in rows and rows[key][1] & 0o100
    file('usr/bin/memlat',(c/'ramfs/memlat').read_bytes(),0o755)
    raw = archive(rows)
    assert unpack(raw) == rows
    packed = sp.check_output(['zstd','-q','-T1','-19','--check',f'--stream-size={len(raw)}','-c'],input=raw)
    assert sp.check_output(['zstd','-dc'],input=packed)==raw
    (c/'initrd.gz').write_bytes(packed)  # inherited path, magic identifies Zstandard
    print('entries',len(rows),'uncompressed',len(raw),'zstd',len(packed),sha(c/'initrd.gz'))


if __name__ == '__main__':
    old = unpack((station/'station.cpio').read_bytes())
    identity()
    init()
    userland()

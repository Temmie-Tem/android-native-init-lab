"""Host-only Debian1 ramdisk. Supply output, retained station2 and ram30-armed."""
from pathlib import Path
import gzip
import hashlib
import ipaddress
import json
import os
import re
import secrets
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
y = here.parent
sys.path[:0] = [str(y/'usb-ssh'), str(y.parents[1]/'platform/base_v2/resident_ram')]
import build_ssh as ssh
import root

os.umask(0o077)
d, station, armed = [Path(x).resolve(strict=True) for x in sys.argv[1:4]]
assert __debug__ and d.parent == ssh.loader.PRIVATE/'analysis'
c = d/'candidate'
keys = d/'keys'
(c/'ramfs').mkdir(exist_ok=True, parents=True)
read = ssh.read
sha = ssh.sha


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
    prefix = read(station/'candidate/init.c','40e50fca44c7a0bb34ada76d8c79dc9a336a20db07b22879667a2542e6ef0800').decode()
    service = read(station/'candidate/service.h','93610c2744c1ca2124bd2f9155c40e8666443c61946ea25795b9ad13fd331ff7').decode()
    prefix = prefix.split('#include "service.h"')[0]
    prefix = prefix[:prefix.index('#include "return.h"')] + '''#define SLOT "/sys/kernel/y2q_slot"
static unsigned return_slot;
''' + prefix[prefix.index('static _Noreturn void park'):]
    prefix = prefix.replace('    reap(0);','    if (return_slot == 1) (void)write_attribute(SLOT, "1");')
    prefix = prefix.replace('    return_slot = slot;', '''    return_slot = slot;
    char val[16];
    snprintf(val, sizeof val, "%u", slot);
    (void)write_attribute(SLOT, val);''')
    service = service[:service.index('static int limit')].replace('static pid_t service;','').replace('static int started;','')
    (c/'init.c').write_text(prefix+service+'\n#include "resident.inc"\n')
    (c/'board.dtb').write_bytes(read(station/'candidate/board.dtb','cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4'))
    # Preserve the original static ELF getpid witness, including its PC/LR.
    source = read(ssh.CONTROL,ssh.PIN).decode()
    code = source[source.index("    elf=c/'ramfs/init'"):source.index("    manifest=")]
    code += source[source.index("    meta['board']"):source.index("def package()")]
    code = code.replace("'-static',","'-static','-ffunction-sections','-fdata-sections','-Wl,--gc-sections','-I',mux,'-I',here,")
    code = code.replace('linux-6.18/init/y2q-trial-data.h','y2q-trial-data.h')
    body = source[source.index('def prepare()'):source.index('def package()')]
    adapter = ssh.local_adapter(ssh.CONTROL,ssh.PIN,[(body,'def prepare(c,nonce,board,mux,here):\n'+code)],{})
    nonce, = re.findall('"([a-f0-9]{32})"', (c/'build-id.h').read_text())
    adapter.prepare(c,nonce,c/'board.dtb',y/'usb-mux',here)
    sp.run(['file',c/'ramfs/init'],check=True)


def userland():
    rows = {k[7:]:v for k,v in root.subtree(armed/'trixie',keys/'client.pub').items() if k.startswith('debian/')}
    def file(name,data,mode=0o644):
        rows[name] = (data if isinstance(data,bytes) else data.encode(),0o100000|mode,0,0,0)
    def edit(name,a,b):
        data = rows[name][0].decode()
        assert a in data
        file(name,data.replace(a,b))
    for name in ['etc/hosts','etc/hostname']:
        edit(name,'s22-resident','s20-resident')
    edit('etc/ssh/sshd_config','/run/host','/etc/ssh/host')
    edit('etc/ssh/sshd_config',' /run/self.pub','')
    file('etc/ssh/host',(keys/'host.openssh').read_bytes(),0o600)
    file('keys.sh','mkdir -p /run/sshd\n')
    del rows['probe.sh']
    edit('etc/nginx.conf','        location = /host { root /run/public; }\n','')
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
        elif name.startswith('bin/') and (row[1] >> 12 == 10 or name[4:] in ['wpa_cli','wpa_supplicant','iw','stage','lease']):
            rows.setdefault('usr/'+name,row)
    for name in ['station','status']:
        file('usr/bin/'+name,(here/name).read_bytes(),0o755)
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
    raw = archive(rows)
    assert unpack(raw) == rows
    packed = sp.check_output(['zstd','-q','-T1','-19','--check',f'--stream-size={len(raw)}','-c'],input=raw)
    assert sp.check_output(['zstd','-dc'],input=packed)==raw
    (c/'initrd.gz').write_bytes(packed)  # inherited path, magic identifies Zstandard
    meta = json.loads((c/'kernel-inputs.json').read_text())
    meta['initrd'] = sha(c/'initrd.gz')
    (c/'kernel-inputs.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('entries',len(rows),'uncompressed',len(raw),'zstd',len(packed),meta['initrd'])


if __name__ == '__main__':
    old = unpack(gzip.decompress(read(station/'candidate/initrd.gz','c2a6a25a3462bc8c5c3d7385c68d588a1273a8445e4be0edb9620e2ed7bc8169')))
    identity()
    init()
    userland()

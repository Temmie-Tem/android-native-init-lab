"""Isolated CT4 DNS and NTP peer for QEMU. No host networking or credentials."""
from ipaddress import IPv4Address
import ast
import hashlib
from pathlib import Path
import subprocess as sp
import sys

import shared


def fixture(work,gateway):
    # Reuse only runtime files from the pinned RAM Debian. Never pass
    # the RAM tar, SSH files, wireless credentials or device identity.
    path=work/'interpreter'
    if not (path/'ready').exists():
        sp.run([sys.executable,'-B',shared.HERE/'clock_vm.py',work],check=True)
    blobs={'debian/'+str(p.relative_to(path)):p.read_bytes() for p in path.rglob('*')
           if p.is_file() and p.name!='ready'}
    for k,v in shared.clock_files().items():
        blobs['debian/'+k]=v
    blobs['debian/etc/resolv.conf']=f'nameserver {gateway}\noptions attempts:1 timeout:1\n'.encode()
    blobs['debian/etc/nsswitch.conf']=b'hosts: dns\n'
    source=ast.parse(blobs['debian/nettime.py'])
    names,=[ast.literal_eval(node.value) for node in source.body if isinstance(node,ast.Assign)
            and node.targets[0].id=='SERVERS']
    stub=(shared.SHARED.parent/'tests/ntp-stub').read_text()
    # Match the generated VM certificates, including trials on later days.
    assert stub.count('1798110000+time.monotonic()')==1
    stub=stub.replace('1798110000+time.monotonic()','time.time()')
    blobs['debian/testpeer']=('NTP_NAMES='+repr(names)+'\n'+stub).encode()
    # Peer addresses are scoped to an isolated veth. No TAP, SLIRP or NIC.
    ips=[]
    for i in range(100):
        ip=IPv4Address(hashlib.sha256(str(i).encode()).digest()[:4])
        if ip.is_global and not ip.is_multicast:
            ips.append(str(ip))
        if len(ips)==len(names):break
    blobs['peer-setup']=('set -e\n'+''.join(f'ip addr add {a}/32 dev lo\n' for a in [str(gateway),*ips])+
        'exec chroot /debian /usr/bin/python3 -IB /testpeer '+str(gateway)+' '+str(gateway)+' '+' '.join(ips)+'\n').encode()
    blobs['time-test']=f'''set -eu
ip route replace default via {gateway} dev wlan0
mkdir -p /debian/run
touch /debian/no-time
if chroot /debian /usr/bin/python3 -IB /clock_boot.py "$1"; then exit 12; fi
test ! -e /debian/run/server1.utc
test ! -e /debian/slot/time
echo CLOCK_NO_QUORUM_REFUSED
rm /debian/no-time
chroot /debian /usr/bin/python3 -IB /clock_boot.py "$1"
grep -q '^source=ntp ' /debian/run/server1.utc
cmp /debian/slot/time /debian/run/server1.utc
echo CLOCK_INDEPENDENT_OK
'''.encode()
    return blobs


if __name__=='__main__':
    import phone as p
    w=Path(sys.argv[1])
    assert w.parent==p.old.PRIVATE/'home-server' and w.name.startswith('run-') and w.resolve()==w
    path=w/'interpreter'
    assert p.sha(p.WORK/'donor.zst')==p.old.DONOR
    ram=p.sk.unpack(p.gzip.compress(p.base.unpack_initrd(p.WORK/'donor.zst'),mtime=0))
    for name,(data,mode,*_) in ram.items():
        if not name.startswith(('debian/usr/lib/python3.13/', 'debian/usr/lib/aarch64-linux-gnu/',
                                'debian/usr/bin/python3','debian/usr/lib/ld-linux-')):
            continue
        if mode&0o170000!=0o100000:continue
        dest=path/name[7:]
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(data)
    (path/'ready').touch()

"""Two CPU fixture, one isolated virtual WLAN, no host network or phone path."""
from pathlib import Path
import ipaddress
import json
import lzma
import os
import re
import subprocess as sp
import sys

local=Path(__file__).resolve().parent
here=local.parents[1]/'ct1/tests'
from tls import tls
tests=here.parents[1]/'base_v1/tests'
sys.path[:0]=[str(tests),str(tests.parent),str(here.parents[1]/'server')]
from slot import acquire
lock=acquire()
import ramdisk as r

p=r.d
case=sys.argv[2]
assert case in ('legacy','trusted','untrusted','full')
rd='ct1.zst' if case=='legacy' else 'candidate/initrd.gz' if case=='full' else 'test.zst'
from overlay import read
arm=p/'tmp/vm-peer'
sp.run(['aarch64-linux-gnu-gcc','-Wall','-Wextra','-Werror','-Os','-s',here/'peer.c','-o',arm],check=True)
sp.run(['file',arm],check=True)
vm={}
def add(name,v,mode=0o644):
    vm[name]=(v if type(v)==bytes else v.encode(),0o100000|mode,0,0,0)

pc=ipaddress.IPv4Address(int(re.search(r'WIFI_PC (\d+)U',(p/'candidate/peers.h').read_text())[1]))
lan=ipaddress.IPv4Network((pc,24),strict=False)
phone=lan[12] if pc!=lan[12] else lan[13]
web=ipaddress.IPv4Address((203<<24)+(113<<8)+2)  # VM TEST-NET-3 only
for name in ('vm-setup','vm-pc'):
    add(name,((local if name=='vm-pc' else here)/name).read_text().replace('WEB',str(web)).replace('PC',str(pc)).replace('PHONE',str(phone)).replace('NETMASK',str(lan.netmask)),0o700)
add('etc/systemd/system/resident-station.service','[Unit]\nDefaultDependencies=no\nAfter=resident-ssh.service\n[Service]\nExecStart=/vm-setup\nStandardOutput=tty\nStandardError=tty\n')
sp.run(['aarch64-linux-gnu-gcc','-Wall','-Wextra','-Werror','-Os','-s',here/'dns.c','-o',p/'tmp/dns'],check=True)
sp.run(['file',p/'tmp/dns'],check=True)
add('dns',(p/'tmp/dns').read_bytes(),0o700)
add('vm-peer',arm.read_bytes(),0o700)
sp.run(['aarch64-linux-gnu-gcc','-Os','-Wall','-Wextra','-Werror','-s',local/'timing.c','-o',p/'tmp/timing'],check=True)
sp.run(['file',p/'tmp/timing'],check=True)
add('timing',(p/'tmp/timing').read_bytes(),0o700)
if case!='legacy':
    add('operator',(p/'keys/ct-operator').read_bytes(),0o600)
    add('known',(p/'keys/ct-known').read_bytes())
ca=tls(p,add)
bundle='seed/etc/ssl/certs/ca-certificates.crt'
if case!='untrusted':
    base=dict(read(sp.check_output(['zstd','-dc',p/'ct1.zst'])))
    add(bundle,base[bundle][0]+b'\n'+ca)
if case=='legacy':
    add('legacy','')
add('seed/fixture','')
vm['seed/etc/systemd/system/first.service.d']=(b'',0o40755,0,0,0)
add('seed/etc/systemd/system/first.service.d/pre.conf','[Service]\nExecStartPre=/bin/sh /isolation-check\n')
add('seed/isolation-check',"""set -eu
# Use the current values even if a permission check unexpectedly fails.
test -e /proc/sys/kernel/hostname
if echo ct1 >/proc/sys/kernel/hostname 2>/dev/null; then exit 9; fi
test -e /sys/fs/cgroup/memory.max
if echo 536870912 >/sys/fs/cgroup/memory.max 2>/dev/null; then exit 10; fi
echo WRITES_DENIED > /extra
""")
# The simulated mirror is beyond the gateway and has no route back to CT1 without NAT.

cache=Path(os.environ['H'])/'debs-20261224'
tree,source,digest=json.loads((Path(os.environ['F'])/'pool.json').read_text())['tree']
assert r.sha(Path(source))==digest
assert r.sha(cache/'InRelease')=='bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870'
assert r.sha(cache/'Packages.xz')=='5b9a010e6730e4019e90fcb81c92ad59f061955890d691b7d111637d3f8d3dab'
add('archive/debian/dists/trixie/InRelease',(cache/'InRelease').read_bytes())
add('archive/debian/dists/trixie/main/binary-arm64/Packages.xz',(cache/'Packages.xz').read_bytes())
add('archive/debian/'+tree,Path(source).read_bytes())
if case!='legacy':
    import hashlib
    assert r.sha(cache/'Packages.xz').encode() in (cache/'InRelease').read_bytes()
    guide,=(entry for entry in lzma.decompress((cache/'Packages.xz').read_bytes()).split(b'\n\n')
            if entry.startswith(b'Package: installation-guide-arm64\n'))
    fields=dict(line.split(b': ',1) for line in guide.splitlines() if b': ' in line)
    for field in (b'Filename',b'SHA256',b'Size'):
        assert fields[field] in (local.parent/'ct-step').read_bytes()
    payload=(b'CT2 isolated transfer\n'*1006012)[:20120232]
    assert len(payload)==20120232
    add('archive/debian/test.bin',payload)
    script=(local.parent/'ct-step').read_text()
    script=re.sub(r'(?m)^    path=pool/.*$', '    path=test.bin',script)
    script=re.sub(r'(?m)^    hash=[a-f0-9]{64}$','    hash='+hashlib.sha256(payload).hexdigest(),script)
    add('seed/ct-step',script,0o755)
# s_server -HTTP expects the complete response on disk. Without a
# Content-Length the APT HTTPS method waits for more body bytes.
by_hash='archive/debian/dists/trixie/main/binary-arm64/by-hash/SHA256/'+r.sha(cache/'Packages.xz')
add(by_hash,(cache/'Packages.xz').read_bytes())
for name,(data,*_) in list(vm.items()):
    if name.startswith('archive/'):
        header=f'HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: {len(data)}\r\nContent-Type: application/octet-stream\r\n\r\n'
        add(name,header.encode()+data)
for path in list(vm):
    for parent in Path(path).parents:
        if str(parent).startswith('archive'):
            vm.setdefault(str(parent),(b'',0o40755,0,0,0))
add('vm-monitor','''#!/bin/sh
export PATH=/usr/bin:/bin:/usr/sbin
for i in 12 15 30 45 60 70 70 70 70 70 5; do
    sleep $i
    echo VM_REPORT
    cat /ct/extra /run/ct1.log /ct/inside.log 2>/dev/null
    ct1-read
    grep -E 'MemTotal|MemAvailable|Shmem' /proc/meminfo
    cat /sys/fs/cgroup/system.slice/ct1.service/box/memory.events 2>/dev/null
    systemctl --no-pager --full status ct1 2>&1 | tail -10
    if grep -q '^END CT1' /run/ct1.result; then break; fi
done
''',0o700)
mon='''    if(action==4) { execl("/vm-monitor","vm-monitor",NULL); _exit(126); }
'''
fault=(tests/'fault.inc').read_text().replace('    if (action==3)',mon+'    if (action==3)')
fixture=(tests/'fixture.py').read_text().replace("(here/'tests/fault.inc').read_text()",repr(fault))
witness=(tests/'peer.c').read_text()
end=witness.index('    _exit(0);',witness.index('dprintf(2, "H0_ACM'))
witness=witness[:end]+r'''    char buf[65536];
    int pos=0;
    for (;;) {
        ssize_t n=read(fd,buf+pos,sizeof buf-pos);
        REQUIRE(n>0);
        pos+=n;
        if(memmem(buf,pos,"END CT1",7)) {
            dprintf(2,"ACM_CT_RESULT pass=%d\n",!!memmem(buf,pos,"RESULT CT1 PASS",15));
            break;
        }
    }
'''+witness[end:]
fixture=fixture.replace("(here/'tests/peer.c').read_text()",repr(witness))
fixture=fixture.replace("rd = c/'initrd.gz'",f"extras.update(vm)\nrd=d/'{rd}'")
cpu=(tests/'guest.py').read_text().split("put(dt,'/','lab,panel-'+case)\n",1)[1].split('login = case==',1)[0]
fixture=fixture.replace("heap = '/reserved",cpu+"\nheap = '/reserved")
fixture=fixture.replace('*virt.qemu(),','*virt.qemu(),"-smp","2",').replace("'4','105'","'4','320'").replace('timeout=113','timeout=330')
label='tls-'+case
sys.argv[2:]=[label,*sys.argv[2:]]
fixture=fixture.replace("assert guest.wait(timeout=330)==0",'''end=time.monotonic()+315
                while time.monotonic()<end and guest.poll() is None:
                    data=log.read_bytes()
                    if b'END CT1' in data and b'VM_REPORT' in data and b'ACM_CT_RESULT' in data and (case=='tls-legacy' or b'SHELL_200_OK' in data):
                        break
                    time.sleep(.4)
                if full:
                    assert guest.wait(timeout=330)==0''')
exec(compile(fixture,str(tests/'fixture.py'),'exec'),dict(vm=vm,case=case,full='full' in sys.argv,__file__=str(tests/'fixture.py')))
from results import verify
print('criterion',case,verify(case))

"""Build a private, networkless server5 firewall + disk service admission fixture."""
import ipaddress
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[6]
W=LAB/'workspace/private/diskroot2/slots'

HONEY=LAB.parent/'android-native-init-lab-honey/workspace/private'
FW=W/'fw'
LIBS=['libnftables.so.1','libnftnl.so.11','libmnl.so.0','libjansson.so.4','libxtables.so.12','libgmp.so.10']
NAMES=['nft_limit.ko','l1-filter','l1.nft','network/lib/ld-linux-aarch64.so.1','network/lib/libc.so.6',
       'network/lib/libm.so.6']+['lib/aarch64-linux-gnu/'+x for x in LIBS]


def extract():
    sys.path.insert(0,str(HERE.parent))
    from s1 import sk,base,gzip,require,sha as digest
    p=HONEY/'scratch/server5/capped/board-final'
    require(digest(p/'init.cpio.zst')=='facb87c3612c8dfc2f491208460fde493245cdc03afa6c059e473b1aee5c439c','server5')
    ram=sk.unpack(gzip.compress(base.unpack_initrd(p/'init.cpio.zst'),mtime=0))
    FW.mkdir(exist_ok=True)
    for name in NAMES:
        target=FW/Path(name).name
        if not target.exists(): target.write_bytes(ram[name][0])
        require(target.read_bytes()==ram[name][0],'firewall inputs')


def policy():
    from cuts import require
    original=(FW/'l1.nft').read_text()
    peers=re.findall(r'oifname "wlan0" meta skuid 0 ip daddr ([.0-9]+) udp dport 48479 ',original)
    ip,=map(ipaddress.IPv4Address,peers)
    require(ip.is_private and not ip.is_loopback and not ip.is_link_local,'binding')
    # A separate CONNECT listener on the existing station must enforce
    # exact names, destination port, SNI and DNS policy. No guest DNS.
    site='table inet l1 {\n'
    add=f'    set fetch {{ type ipv4_addr; flags timeout; timeout 300s; elements = {{ {ip} }}; }}\n'
    nft=original.replace('\n'+site,'\n'+site+add)
    for anchor,rule in [
            ('iifname "lo" tcp dport','iifname "wlan0" ip saddr @fetch tcp sport 3143 ct direction reply ct state established counter accept'),
            ('meta skuid { 981, 982 }','oifname "wlan0" meta skuid 42 ip daddr @fetch tcp dport 3143 ct direction original ct state { new, established } counter accept')]:
        require(nft.count(anchor)==1,'firewall changed')
        nft=nft.replace(anchor,rule+'\n        '+anchor)
    require(nft.count(add)==1 and nft.count('policy drop;')==3,'set mismatch')
    # In a deployment insert the timed element only at fetch time, remove at end.
    apt=configuration(ip)
    sources='\n'.join(f'''Types: deb
URIs: https://deb.debian.org/{archive}
Suites: {suite}
Components: main
Architectures: arm64
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
''' for archive,suite in [('debian','trixie trixie-updates'),('debian-security','trixie-security')])
    return {'policy/empty/.keep':b'','l1.nft':nft.encode(),'policy/apt.conf':apt.encode(),'policy/debian.sources':sources.encode(),
            'policy/preferences':b'Package: linux-image* linux-headers* linux-base initramfs-tools* dracut* flash-kernel *-bootloader* grub* u-boot* firmware-* unattended-upgrades\nPin: version *\nPin-Priority: -1\n',
            'policy/policy-rc.d':b'#!/bin/sh\nexit 101\n','policy/probe':(HERE/'probe.sh').read_bytes()}


def configuration(ip):
    return f'''Dir::Etc::SourceList "/run/debian.sources";
Dir::Etc::SourceParts "/run/empty";
Dir::Etc::preferences "/run/preferences";
Dir::Etc::preferencesparts "/run/empty";
Dir::Etc::main "/dev/null";
Dir::Etc::parts "/run/empty";
Acquire::https::Proxy "http://{ip}:3143/";
Acquire::https::Verify-Peer "true";
Acquire::https::Verify-Host "true";
Acquire::https::AllowRedirect "false";
Acquire::http::AllowRedirect "false";
Acquire::EnableSrvRecords "false";
Acquire::ForceIPv4 "true";
Acquire::Check-Date "true";
Acquire::Check-Valid-Until "true";
Acquire::AllowInsecureRepositories "false";
Acquire::AllowDowngradeToInsecureRepositories "false";
Acquire::Retries "0";
APT::Update::Error-Mode "any";
APT::Get::AllowUnauthenticated "false";
APT::Periodic::Enable "0";
APT::Sandbox::User "_apt";
'''


def test():
    from cuts import OLD, BASE, run, image, require
    sp.run(['aarch64-linux-gnu-gcc','-Wall','-Werror','-O2','-static',HERE/'supervised.c',
            '-o',W/'supervised'],check=True)
    sp.run(['file',W/'supervised'],check=True)
    blobs={'init':(W/'supervised').read_bytes(),'disk.ko':(OLD/'vm/plain/virtio_blk.ko').read_bytes()}
    blobs.update({'fw/'+Path(n).name:(FW/Path(n).name).read_bytes() for n in NAMES if n!='l1.nft'})
    blobs.update(policy())
    label=Path(tempfile.mkdtemp(prefix='probe-',dir=W)).name
    print(label,flush=True)
    import json
    rows=[json.loads(x) for x in (W/'results.jsonl').read_text().splitlines()]
    partial=W/(next(v['case'] for v in rows if v['result']=='unpacked dirty present')+'.ext4')
    for case,disk,second,expected,accept in [('control',W/'control.ext4',False,True,True),
            ('partial',partial,False,True,False),('absent',BASE,False,True,False),
            ('rollback',partial,True,False,True)]:
        name=label+'/'+case
        inputs=blobs.copy()
        if second: inputs['second']=b''
        if expected: inputs['policy/expect-tree']=b''
        image(W/(name+'.gz'),inputs)
        raw,_=run(name,name,[(disk,False)])
        require('RULES_OK' in raw and 'RAM_PID1_ALIVE' in raw and
                ('RAM_RESCUE' in raw)==(not accept) and ('SLOT_ACCEPTED' in raw)==accept,case)
        if accept:
            uris=re.findall(r"^'([^']+)'",raw,re.M)
            require('W: ' not in raw and 'E: ' not in raw and 'POLICY_OK' in raw and sorted(uris)==sorted(
                'https://deb.debian.org/'+archive+'/dists/'+suite+'/InRelease'
                for archive,suite in [('debian','trixie'),('debian','trixie-updates'),
                                      ('debian-security','trixie-security')]),'unexpected source')
        print(case,'accepted' if accept else 'RAM',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    for step in sys.argv[1:]:
        if step=='extract': extract()
        elif step=='test': sp.run([sys.executable,'-B',__file__,'probe'],check=True)
        elif step=='probe': test()
        else: raise ValueError('step')
